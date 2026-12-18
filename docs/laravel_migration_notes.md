# Ghi chú nhánh chuyển đổi sang Laravel (Production Migration Notes)

Tài liệu này theo dõi cách ánh xạ kiến trúc giữa **bản Demo Python (`PydanticAI + FastAPI`)** và **hệ thống LiteBoard Production (`Laravel Control Plane + Python telemetry-service`)**.

## 1. Chiến lược tách lớp khuyến nghị

```text
+-------------------------------------------------------------------+
| Shared Contracts (Language-Agnostic JSON - Dùng chung 100%)       |
| - dashboard.schema.json (LiteBoard DSL v1)                        |
| - ir.schema.json (Dashboard IR v1)                                |
| - widget-registry/*/metadata.json + template.json                 |
+-------------------------------------------------------------------+
          ^                                         ^
          |                                         |
+---------+----------------------+     +------------+---------------+
| Laravel Control Plane (PHP)    |     | AI Service (Python)        |
| - DashboardCompiler            | <-- | - PydanticAI Agent         |
| - Structural/Semantic/Perm Val |     | - Context Discovery Tools  |
| - Eloquent / PostgreSQL        |     | - Rule Recommendation      |
| - Save Dashboard & Audit Log   |     | - Repair Loop              |
+--------------------------------+     +----------------------------+
```

> **Tại sao giữ `ai-service` bên Python nhưng đặt `Compiler + Validator` ở Laravel?**
> - Laravel Control Plane đã giữ DB `devices`, `device_profiles`, `dashboards`, `users/orgs` và phân quyền (Policy/Gate). Đặt `Validator` & `Compiler` ở Laravel đảm bảo **không bao giờ tin mù quáng AI** và **không tốn chi phí đồng bộ DB phân quyền**.
> - `ai-service` (Python) nằm cùng phía với `telemetry-service` (Python), tận dụng hệ sinh thái `pydantic-ai` / OpenAI / Gemini SDK mà không làm nghẽn luồng ingest telemetry hay PHP-FPM workers.

---

## 2. Bảng ánh xạ từng bước triển khai

### Bước 1 — LiteBoard DSL & Context Models
| Thành phần Python (Demo) | Tương ứng bên Laravel | Ghi chú chuyển đổi |
|---|---|---|
| `dashboard_core.schemas.dashboard.LiteBoardDashboard` | `App\Dashboard\Contracts\LiteBoardDashboardData` (hoặc Spatie Data / JSON Schema) | Export JSON Schema từ Python (`export_dashboard_json_schema()`) và validate ở PHP bằng `opis/json-schema`. |
| `ai_dashboard.context.store.AuthContext` | `App\Support\TenantContext` (`auth()->user()`, `currentOrganizationId()`) | Laravel inject từ Sanctum/Session middleware; tuyệt đối không nhận `org_id` từ LLM prompt. |
| `DeviceProfileRecord` + `TelemetryMetricMeta` | `App\Models\DeviceProfile` + cột JSONB `telemetry_schema` | Cần bổ sung trường semantic metadata (`unit`, `semantic_type`, `measurement_type`, `expected_range`, `visualization_hints`) vào `device_profiles`. |
| `DeviceRecord` | `App\Models\Device` | Query luôn đi qua global scope `where('organization_id', $orgId)`. |
| `AlarmRecord` | `App\Models\Alarm` | Expose qua internal Context API `/internal/context/alarms`. |
