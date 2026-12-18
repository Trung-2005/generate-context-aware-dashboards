"""Pydantic models for the real LiteBoard Dashboard JSON DSL (see demo.json).

This module is strictly deterministic (no AI dependencies) and defines the exact
target contract produced by the Dashboard Compiler.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TimewindowPreset = Literal["15m", "1h", "6h", "24h", "7d", "30d"]
AggregationFunction = Literal["none", "avg", "min", "max", "sum", "count"]


class AggregationConfig(BaseModel):
    """Time-series aggregation settings inside a dashboard or widget timewindow."""

    model_config = ConfigDict(extra="forbid")

    function: AggregationFunction = "none"
    interval: str = Field(default="1m", min_length=2)


class TimewindowConfig(BaseModel):
    """Dashboard or widget-level timewindow specification."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["relative", "fixed"] = "relative"
    last: TimewindowPreset = "24h"
    aggregation: AggregationConfig | None = None


class ProfileAliasTarget(BaseModel):
    """Alias pointing to a device profile UUID (multi-device scope)."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["profile"] = "profile"
    device_profile_id: str = Field(min_length=1)


class DeviceAliasTarget(BaseModel):
    """Alias pointing to a single device UUID."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["device"] = "device"
    device_id: str = Field(min_length=1)


AliasTarget = Annotated[
    ProfileAliasTarget | DeviceAliasTarget,
    Field(discriminator="type"),
]


class SeriesInputRef(BaseModel):
    """Binding between a variable name in `expr` and an (alias, telemetry key) pair."""

    model_config = ConfigDict(extra="forbid")

    alias: str = Field(min_length=1)
    key: str = Field(min_length=1)


class WidgetSeries(BaseModel):
    """One data series or table column rendered by a widget."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1)
    inputs: dict[str, SeriesInputRef] = Field(min_length=1)
    expr: str = Field(min_length=1)


class WidgetLayout(BaseModel):
    """Position and size on LiteBoard's 24-column responsive grid."""

    model_config = ConfigDict(extra="forbid")

    x: int = Field(ge=0, lt=24)
    y: int = Field(ge=0)
    w: int = Field(ge=1, le=24)
    h: int = Field(ge=1)

    @model_validator(mode="after")
    def _validate_grid_bounds(self) -> WidgetLayout:
        if self.x + self.w > 24:
            raise ValueError(
                f"Widget layout exceeds 24-column grid: x={self.x}, w={self.w} (x + w = {self.x + self.w})"
            )
        return self

    def overlaps(self, other: WidgetLayout) -> bool:
        """Return True if this rectangle overlaps with `other` on the 2D grid."""
        horizontal = self.x < (other.x + other.w) and (self.x + self.w) > other.x
        vertical = self.y < (other.y + other.h) and (self.y + self.h) > other.y
        return horizontal and vertical


class CustomWidgetSettings(BaseModel):
    """Settings payload for `type == 'custom'` widgets (HTML/CSS/JS + ECharts)."""

    model_config = ConfigDict(extra="forbid")

    data: Literal["latest", "series"]
    libraries: list[str] = Field(default_factory=list)
    html: str = Field(min_length=1)
    css: str = ""
    js: str = Field(min_length=1)


class TableWidgetSettings(BaseModel):
    """Settings payload for `type == 'table'` widgets."""

    model_config = ConfigDict(extra="forbid")

    page_size: int = Field(default=10, ge=1, le=100)


class LiteBoardWidget(BaseModel):
    """Single widget definition in the LiteBoard Dashboard DSL."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    type: Literal["custom", "table"]
    title: str = Field(min_length=1)
    layout: WidgetLayout
    timewindow: TimewindowConfig | None = None
    series: list[WidgetSeries] = Field(min_length=1)
    settings: CustomWidgetSettings | TableWidgetSettings

    @model_validator(mode="after")
    def _validate_settings_match_type(self) -> LiteBoardWidget:
        if self.type == "custom" and not isinstance(self.settings, CustomWidgetSettings):
            raise ValueError("Widget with type='custom' requires CustomWidgetSettings")
        if self.type == "table" and not isinstance(self.settings, TableWidgetSettings):
            raise ValueError("Widget with type='table' requires TableWidgetSettings")
        return self


class LiteBoardDashboard(BaseModel):
    """Top-level LiteBoard Dashboard JSON DSL contract (schema_version = 1)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    timewindow: TimewindowConfig
    aliases: dict[str, AliasTarget]
    widgets: list[LiteBoardWidget] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_references_and_layout(self) -> LiteBoardDashboard:
        # 1. Every widget ID must be unique.
        seen_ids: set[str] = set()
        for widget in self.widgets:
            if widget.id in seen_ids:
                raise ValueError(f"Duplicate widget id: '{widget.id}'")
            seen_ids.add(widget.id)

            # 2. Every series input alias must be declared in `aliases`.
            for s in widget.series:
                for var_name, input_ref in s.inputs.items():
                    if input_ref.alias not in self.aliases:
                        raise ValueError(
                            f"Widget '{widget.id}' series '{s.label}' input '{var_name}' "
                            f"references undeclared alias '{input_ref.alias}'"
                        )

        # 3. No two widgets may overlap on the 24-column grid.
        for i, w1 in enumerate(self.widgets):
            for w2 in self.widgets[i + 1 :]:
                if w1.layout.overlaps(w2.layout):
                    raise ValueError(
                        f"Layout overlap between widget '{w1.id}' ({w1.layout.model_dump()}) "
                        f"and '{w2.id}' ({w2.layout.model_dump()})"
                    )

        return self


def export_dashboard_json_schema() -> dict[str, Any]:
    """Export the JSON Schema for LiteBoardDashboard (reusable by Laravel/other services)."""
    return LiteBoardDashboard.model_json_schema()
