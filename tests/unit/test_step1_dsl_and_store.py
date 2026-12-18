"""Step 1 unit tests: LiteBoard Dashboard DSL (demo.json) & MockIoTStore."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from ai_dashboard.context import MockIoTStore
from dashboard_core.schemas import (
    LiteBoardDashboard,
    export_dashboard_json_schema,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_JSON_PATH = REPO_ROOT / "demo.json"


def test_real_demo_json_parses_cleanly() -> None:
    """The real LiteBoard example in demo.json must validate 100% against our DSL schema."""
    raw = json.loads(DEMO_JSON_PATH.read_text(encoding="utf-8"))
    dashboard = LiteBoardDashboard.model_validate(raw)

    assert dashboard.schema_version == 1
    assert dashboard.timewindow.last == "30d"
    assert len(dashboard.aliases) == 3
    assert len(dashboard.widgets) == 4
    assert dashboard.widgets[0].id == "w_live_custom_gauge"
    assert dashboard.widgets[2].type == "table"

    # Round-trip back to dict should preserve all top-level keys and widget counts
    dumped = dashboard.model_dump(mode="json")
    assert dumped["aliases"] == raw["aliases"]
    assert len(dumped["widgets"]) == len(raw["widgets"])


def test_dashboard_json_schema_exportable() -> None:
    """JSON Schema export works for sharing contracts with Laravel/external validators."""
    schema = export_dashboard_json_schema()
    assert schema["type"] == "object"
    assert "aliases" in schema["properties"]
    assert "widgets" in schema["properties"]


def test_rejects_undeclared_alias_reference() -> None:
    """Series inputs referencing an alias missing from `aliases` must fail validation."""
    raw = json.loads(DEMO_JSON_PATH.read_text(encoding="utf-8"))
    raw["widgets"][0]["series"][0]["inputs"]["v"]["alias"] = "nonexistent_device"

    with pytest.raises(ValidationError, match="undeclared alias"):
        LiteBoardDashboard.model_validate(raw)


def test_rejects_layout_out_of_24_col_bounds() -> None:
    """Widgets exceeding x + w > 24 must fail validation."""
    raw = json.loads(DEMO_JSON_PATH.read_text(encoding="utf-8"))
    raw["widgets"][0]["layout"] = {"x": 20, "y": 0, "w": 8, "h": 8}

    with pytest.raises(ValidationError, match="24-column grid"):
        LiteBoardDashboard.model_validate(raw)


def test_rejects_overlapping_widgets() -> None:
    """Two widgets sharing grid coordinates must fail validation."""
    raw = json.loads(DEMO_JSON_PATH.read_text(encoding="utf-8"))
    # Move widget 1 onto widget 0's (x=0, y=0, w=8, h=8) area
    raw["widgets"][1]["layout"] = {"x": 4, "y": 0, "w": 8, "h": 8}

    with pytest.raises(ValidationError, match="Layout overlap"):
        LiteBoardDashboard.model_validate(raw)


def test_rejects_mismatched_widget_type_and_settings() -> None:
    """A 'table' widget cannot carry CustomWidgetSettings."""
    raw = json.loads(DEMO_JSON_PATH.read_text(encoding="utf-8"))
    raw["widgets"][2]["settings"] = raw["widgets"][0]["settings"]

    with pytest.raises(ValidationError):
        LiteBoardDashboard.model_validate(raw)


def test_mock_iot_store_matches_demo_json_uuids_and_tenants() -> None:
    """MockIoTStore seeds the exact demo.json UUIDs plus isolated tenant B data."""
    store = MockIoTStore()
    raw = json.loads(DEMO_JSON_PATH.read_text(encoding="utf-8"))

    spindles_uuid = raw["aliases"]["spindles"]["device_profile_id"]
    spindle01_uuid = raw["aliases"]["spindle01"]["device_id"]
    compressors_uuid = raw["aliases"]["compressors"]["device_profile_id"]

    assert spindles_uuid in store.profiles
    assert compressors_uuid in store.profiles
    assert spindle01_uuid in store.devices
    assert store.devices[spindle01_uuid].org_id == "org_factory_a"

    # Tenant B exists and is separate from org_factory_a
    beta_devices = [d for d in store.devices.values() if d.org_id == "org_factory_b"]
    assert len(beta_devices) == 1
    assert beta_devices[0].alias == "spindle_b_01"

    # Statistics and active alarms are deterministic
    spindle03 = next(d for d in store.devices.values() if d.alias == "spindle03")
    stats = store.compute_statistics(spindle03, "vibration", last="24h")
    assert stats.latest == 4.8
    assert stats.anomaly_score >= 0.65
