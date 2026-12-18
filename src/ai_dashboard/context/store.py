"""Mock Industrial IoT Store with rich semantic metadata and multi-tenant isolation.

The UUIDs for `spindles`, `spindle01`, and `compressors` intentionally match `demo.json`
so golden compilation tests produce identical references to the real LiteBoard example.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field


class AuthContext(BaseModel):
    """Caller identity and tenant scope enforced on every Context & Validator call."""

    user_id: str
    org_id: str
    role: Literal["admin", "operator", "viewer"] = "operator"


class TelemetryMetricMeta(BaseModel):
    """Semantic metadata describing a telemetry key in a Device Profile."""

    key: str
    type: Literal["number", "boolean", "string"] = "number"
    unit: str
    semantic_type: str
    description: str
    measurement_type: Literal["gauge", "counter", "state"] = "gauge"
    expected_range: tuple[float, float]
    sampling_interval_sec: int = 60
    aggregation: list[Literal["avg", "max", "min", "sum", "count"]] = Field(
        default_factory=lambda: ["avg", "max", "min"]
    )
    visualization_hints: list[str] = Field(default_factory=list)


class DeviceProfileRecord(BaseModel):
    """Device profile entity owning a set of telemetry metrics."""

    id: str
    org_id: str
    alias: str
    name: str
    description: str
    telemetry_schema: list[TelemetryMetricMeta]


class DeviceRecord(BaseModel):
    """Physical or logical IoT device belonging to a profile and organization."""

    id: str
    org_id: str
    profile_id: str
    profile_alias: str
    alias: str
    name: str
    status: Literal["online", "warning", "offline"]
    location: str
    attributes: dict[str, str | float | int] = Field(default_factory=dict)


class TelemetryPoint(BaseModel):
    """Single timestamped telemetry reading."""

    ts: str
    value: float


class TelemetryStatSummary(BaseModel):
    """Aggregated telemetry statistics over a requested timewindow."""

    device_id: str
    device_alias: str
    key: str
    unit: str
    latest: float
    min: float
    max: float
    avg: float
    std: float
    anomaly_score: float = Field(ge=0.0, le=1.0)


class AlarmRecord(BaseModel):
    """Active or historical alarm associated with a device."""

    alarm_id: str
    org_id: str
    device_id: str
    device_alias: str
    severity: Literal["CRITICAL", "WARNING", "INFO"]
    metric_key: str
    title: str
    message: str
    current_value: float
    threshold: float
    status: Literal["ACTIVE", "ACKNOWLEDGED", "CLEARED"] = "ACTIVE"
    triggered_at: str


class MockIoTStore:
    """In-memory Industrial IoT dataset seeded for multi-tenant demos & testing."""

    def __init__(self) -> None:
        self.profiles: dict[str, DeviceProfileRecord] = {}
        self.devices: dict[str, DeviceRecord] = {}
        self.latest_telemetry: dict[str, dict[str, float]] = {}
        self.alarms: list[AlarmRecord] = []
        self._seed()

    def _seed(self) -> None:
        # ------------------------------------------------------------------
        # Tenant 1: org_factory_a ("Nhà máy Alpha")
        # ------------------------------------------------------------------
        spindles_profile = DeviceProfileRecord(
            id="01a2553b-823e-7381-b55a-5776b2b1ebea",  # Exact UUID from demo.json
            org_id="org_factory_a",
            alias="spindles",
            name="CNC Spindle",
            description="High-speed CNC milling spindle units",
            telemetry_schema=[
                TelemetryMetricMeta(
                    key="temperature",
                    type="number",
                    unit="°C",
                    semantic_type="temperature",
                    description="Spindle bearing housing temperature",
                    measurement_type="gauge",
                    expected_range=(20.0, 85.0),
                    sampling_interval_sec=60,
                    aggregation=["avg", "max", "min"],
                    visualization_hints=["temperature_gauge", "multi_metric_trend", "device_table"],
                ),
                TelemetryMetricMeta(
                    key="rpm",
                    type="number",
                    unit="rpm",
                    semantic_type="rotational_speed",
                    description="Spindle rotational speed",
                    measurement_type="gauge",
                    expected_range=(0.0, 12000.0),
                    sampling_interval_sec=60,
                    aggregation=["avg", "max", "min"],
                    visualization_hints=["multi_metric_trend", "device_table"],
                ),
                TelemetryMetricMeta(
                    key="vibration",
                    type="number",
                    unit="mm/s",
                    semantic_type="vibration",
                    description="Spindle radial vibration velocity RMS",
                    measurement_type="gauge",
                    expected_range=(0.0, 3.5),
                    sampling_interval_sec=60,
                    aggregation=["avg", "max", "min"],
                    visualization_hints=["multi_metric_trend", "device_table"],
                ),
                TelemetryMetricMeta(
                    key="load",
                    type="number",
                    unit="%",
                    semantic_type="utilization",
                    description="Spindle motor load percentage",
                    measurement_type="gauge",
                    expected_range=(0.0, 100.0),
                    sampling_interval_sec=60,
                    aggregation=["avg", "max", "min"],
                    visualization_hints=["multi_metric_trend", "device_table"],
                ),
            ],
        )

        compressors_profile = DeviceProfileRecord(
            id="01a2553b-824e-718b-97e6-2a289c005dad",  # Exact UUID from demo.json
            org_id="org_factory_a",
            alias="compressors",
            name="Air Compressor",
            description="Plant compressed air screw compressors",
            telemetry_schema=[
                TelemetryMetricMeta(
                    key="pressure",
                    type="number",
                    unit="bar",
                    semantic_type="pressure",
                    description="Discharge air pressure",
                    measurement_type="gauge",
                    expected_range=(5.0, 8.5),
                    sampling_interval_sec=60,
                    aggregation=["avg", "max", "min"],
                    visualization_hints=["multi_metric_trend", "device_table"],
                ),
                TelemetryMetricMeta(
                    key="power",
                    type="number",
                    unit="kW",
                    semantic_type="power",
                    description="Compressor electrical power draw",
                    measurement_type="gauge",
                    expected_range=(5.0, 32.0),
                    sampling_interval_sec=60,
                    aggregation=["avg", "max", "sum"],
                    visualization_hints=["multi_metric_trend", "device_table", "kpi_card"],
                ),
                TelemetryMetricMeta(
                    key="temperature",
                    type="number",
                    unit="°C",
                    semantic_type="temperature",
                    description="Oil separator outlet temperature",
                    measurement_type="gauge",
                    expected_range=(25.0, 82.0),
                    sampling_interval_sec=60,
                    aggregation=["avg", "max", "min"],
                    visualization_hints=["temperature_gauge", "multi_metric_trend", "device_table"],
                ),
            ],
        )

        # ------------------------------------------------------------------
        # Tenant 2: org_factory_b ("Nhà máy Beta") — for permission isolation
        # ------------------------------------------------------------------
        beta_spindles_profile = DeviceProfileRecord(
            id="01b99999-0000-7000-8000-000000000001",
            org_id="org_factory_b",
            alias="spindles_beta",
            name="Beta CNC Spindle",
            description="Isolated tenant B spindle units",
            telemetry_schema=spindles_profile.telemetry_schema,
        )

        for p in (spindles_profile, compressors_profile, beta_spindles_profile):
            self.profiles[p.id] = p

        # Devices for org_factory_a
        seeded_devices = [
            DeviceRecord(
                id="01a2553b-8257-725d-b45f-5b90056126f8",  # Exact UUID from demo.json
                org_id="org_factory_a",
                profile_id=spindles_profile.id,
                profile_alias="spindles",
                alias="spindle01",
                name="Spindle 01",
                status="online",
                location="Line A - Bay 1",
                attributes={"manufacturer": "Fanuc", "max_rpm": 12000},
            ),
            DeviceRecord(
                id="01a2553b-8257-725d-b45f-5b90056126f9",
                org_id="org_factory_a",
                profile_id=spindles_profile.id,
                profile_alias="spindles",
                alias="spindle02",
                name="Spindle 02",
                status="online",
                location="Line A - Bay 2",
                attributes={"manufacturer": "Fanuc", "max_rpm": 12000},
            ),
            DeviceRecord(
                id="01a2553b-8257-725d-b45f-5b90056126fa",
                org_id="org_factory_a",
                profile_id=spindles_profile.id,
                profile_alias="spindles",
                alias="spindle03",
                name="Spindle 03",
                status="warning",
                location="Line A - Bay 3",
                attributes={"manufacturer": "Fanuc", "max_rpm": 12000},
            ),
            DeviceRecord(
                id="01a2553b-8257-725d-b45f-5b90056126fb",
                org_id="org_factory_a",
                profile_id=spindles_profile.id,
                profile_alias="spindles",
                alias="spindle04",
                name="Spindle 04",
                status="offline",
                location="Line A - Bay 4",
                attributes={"manufacturer": "Siemens", "max_rpm": 10000},
            ),
            DeviceRecord(
                id="01a2553b-8260-7100-a001-000000000001",
                org_id="org_factory_a",
                profile_id=compressors_profile.id,
                profile_alias="compressors",
                alias="compressor01",
                name="Compressor 01",
                status="online",
                location="Utility Room 1",
                attributes={"rated_kw": 25},
            ),
            DeviceRecord(
                id="01a2553b-8260-7100-a001-000000000002",
                org_id="org_factory_a",
                profile_id=compressors_profile.id,
                profile_alias="compressors",
                alias="compressor02",
                name="Compressor 02",
                status="online",
                location="Utility Room 1",
                attributes={"rated_kw": 25},
            ),
            DeviceRecord(
                id="01a2553b-8260-7100-a001-000000000003",
                org_id="org_factory_a",
                profile_id=compressors_profile.id,
                profile_alias="compressors",
                alias="compressor03",
                name="Compressor 03",
                status="warning",
                location="Utility Room 2",
                attributes={"rated_kw": 30},
            ),
            # Tenant 2 device (org_factory_b)
            DeviceRecord(
                id="01b99999-0000-7000-8000-000000000011",
                org_id="org_factory_b",
                profile_id=beta_spindles_profile.id,
                profile_alias="spindles_beta",
                alias="spindle_b_01",
                name="Beta Spindle 01",
                status="online",
                location="Factory B - Line 1",
                attributes={"manufacturer": "Haas", "max_rpm": 10000},
            ),
        ]

        for d in seeded_devices:
            self.devices[d.id] = d

        self.latest_telemetry = {
            "spindle01": {"temperature": 68.4, "rpm": 8200.0, "vibration": 1.2, "load": 64.0},
            "spindle02": {"temperature": 72.1, "rpm": 7800.0, "vibration": 1.6, "load": 71.0},
            "spindle03": {"temperature": 89.0, "rpm": 8500.0, "vibration": 4.8, "load": 92.0},
            "spindle04": {"temperature": 31.2, "rpm": 0.0, "vibration": 0.0, "load": 0.0},
            "compressor01": {"pressure": 7.2, "power": 22.0, "temperature": 64.5},
            "compressor02": {"pressure": 6.8, "power": 18.4, "temperature": 61.0},
            "compressor03": {"pressure": 8.6, "power": 29.5, "temperature": 82.0},
            "spindle_b_01": {"temperature": 66.0, "rpm": 7500.0, "vibration": 1.1, "load": 58.0},
        }

        now_iso = datetime.now(timezone.utc).isoformat()
        self.alarms = [
            AlarmRecord(
                alarm_id="alm_001",
                org_id="org_factory_a",
                device_id="01a2553b-8257-725d-b45f-5b90056126fa",
                device_alias="spindle03",
                severity="CRITICAL",
                metric_key="vibration",
                title="High Spindle Vibration",
                message="Spindle 03 vibration (4.8 mm/s) exceeds 3.5 mm/s threshold",
                current_value=4.8,
                threshold=3.5,
                status="ACTIVE",
                triggered_at=now_iso,
            ),
            AlarmRecord(
                alarm_id="alm_002",
                org_id="org_factory_a",
                device_id="01a2553b-8257-725d-b45f-5b90056126fa",
                device_alias="spindle03",
                severity="WARNING",
                metric_key="temperature",
                title="Spindle Overheating",
                message="Spindle 03 temperature (89.0 °C) exceeds 85.0 °C threshold",
                current_value=89.0,
                threshold=85.0,
                status="ACTIVE",
                triggered_at=now_iso,
            ),
            AlarmRecord(
                alarm_id="alm_003",
                org_id="org_factory_a",
                device_id="01a2553b-8260-7100-a001-000000000003",
                device_alias="compressor03",
                severity="WARNING",
                metric_key="pressure",
                title="Elevated Discharge Pressure",
                message="Compressor 03 pressure (8.6 bar) exceeds 8.5 bar threshold",
                current_value=8.6,
                threshold=8.5,
                status="ACTIVE",
                triggered_at=now_iso,
            ),
            AlarmRecord(
                alarm_id="alm_b_001",
                org_id="org_factory_b",
                device_id="01b99999-0000-7000-8000-000000000011",
                device_alias="spindle_b_01",
                severity="WARNING",
                metric_key="temperature",
                title="Beta Spindle Warning",
                message="Tenant B private alarm (must never leak to org_factory_a)",
                current_value=86.0,
                threshold=85.0,
                status="ACTIVE",
                triggered_at=now_iso,
            ),
        ]

    # ------------------------------------------------------------------
    # Deterministic time-series synthesis for preview & statistics
    # ------------------------------------------------------------------
    def generate_series(
        self,
        device_alias: str,
        key: str,
        last: str = "24h",
        points_count: int = 36,
    ) -> list[TelemetryPoint]:
        """Generate deterministic synthetic time-series ending at the latest reading."""
        base_map = self.latest_telemetry.get(device_alias, {})
        latest_val = base_map.get(key, 0.0)

        hours_map = {"15m": 0.25, "1h": 1, "6h": 6, "24h": 24, "7d": 168, "30d": 720}
        total_hours = hours_map.get(last, 24)
        end_time = datetime(2026, 12, 12, 16, 0, 0, tzinfo=timezone.utc)
        step = timedelta(hours=total_hours / max(points_count - 1, 1))

        # Amplitude scaled reasonably to metric magnitude
        amp = max(abs(latest_val) * 0.06, 0.2) if latest_val > 0 else 0.0
        phase = sum(ord(c) for c in f"{device_alias}:{key}") % 7

        series: list[TelemetryPoint] = []
        for idx in range(points_count):
            ts = (end_time - step * (points_count - 1 - idx)).isoformat()
            if idx == points_count - 1:
                val = latest_val
            else:
                wave = math.sin((idx + phase) * 0.45) * amp
                drift = (idx / points_count - 0.8) * (amp * 0.5) if device_alias == "spindle03" else 0.0
                val = round(max(0.0, latest_val + wave + drift), 2)
            series.append(TelemetryPoint(ts=ts, value=val))
        return series

    def compute_statistics(self, device: DeviceRecord, key: str, last: str = "24h") -> TelemetryStatSummary:
        """Compute deterministic summary stats + anomaly_score for a device metric."""
        points = self.generate_series(device.alias, key, last=last)
        values = [p.value for p in points]
        n = len(values)
        avg_v = sum(values) / n
        var_v = sum((v - avg_v) ** 2 for v in values) / n
        std_v = math.sqrt(var_v)

        profile = self.profiles[device.profile_id]
        meta = next(m for m in profile.telemetry_schema if m.key == key)
        lo, hi = meta.expected_range
        latest_v = values[-1]

        if latest_v > hi:
            anomaly = min(1.0, 0.65 + (latest_v - hi) / max(hi - lo, 1.0))
        elif device.status == "offline":
            anomaly = 0.5
        else:
            anomaly = max(0.0, min(0.4, abs(latest_v - avg_v) / max(hi - lo, 1.0)))

        return TelemetryStatSummary(
            device_id=device.id,
            device_alias=device.alias,
            key=key,
            unit=meta.unit,
            latest=round(latest_v, 2),
            min=round(min(values), 2),
            max=round(max(values), 2),
            avg=round(avg_v, 2),
            std=round(std_v, 2),
            anomaly_score=round(anomaly, 2),
        )
