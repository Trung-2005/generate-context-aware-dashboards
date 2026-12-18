# Kế hoạch triển khai & Quy trình thử nghiệm: AI Dashboard Builder (Context-Aware Demo)

> **Nguồn đối chiếu**:
> - Tài liệu kiến trúc 7 phase / 3 milestone: `https://chatgpt.com/s/t_6b1c16738dd4819186c33a910d1ec13b`
> - Tài liệu bài toán & 3 cấp độ AI Dashboard: `https://chatgpt.com/share/6b1a0177-1dac-83ec-8d41-779825b63ef5`
> - **LiteBoard Dashboard JSON DSL thực tế**: [demo.json](file:///D:/GenerateContext-awareDashboards/demo.json)
> - **Môi trường khởi tạo hiện tại**: [demo.py](file:///D:/GenerateContext-awareDashboards/demo.py) (Python, `pydantic`, `pydantic_ai` với `google:gemini-4-hydrogen`).

---

## 1. Phân tích LiteBoard Dashboard DSL thực tế (từ `demo.json`)

Qua [demo.json](file:///D:/GenerateContext-awareDashboards/demo.json), cấu trúc đích mà Compiler phải sinh ra đã hoàn toàn rõ ràng:

```text
LiteBoard Dashboard JSON (schema_version = 1)
├── timewindow: { mode: "relative", last: "30d", aggregation: { function, interval } }
├── aliases:
│   ├── "<profile_alias>": { type: "profile", device_profile_id: "<UUID>" }
│   └── "<device_alias>":  { type: "device",  device_id: "<UUID>" }
└── widgets[] (lưới 24 cột: x, y, w, h)
    ├── type = "custom"
    │   ├── series[]: { label, inputs: { "v": { alias, key } }, expr }
    │   └── settings: { data: "latest" | "series", libraries: ["echarts"], html, css, js }
    │       └── js gọi `liteboard.onData((data) => ...)` nhận `data.cells[0]` (latest) hoặc `data.lines` (series)
    └── type = "table"
        ├── series[]: các cột của bảng (hỗ trợ expression như `round(v * 14.5038, 1)`)
        └── settings: { page_size: 10 }
```

**Ý nghĩa quan trọng cho bản Demo**:
1. Giao diện Preview (Web UI) sẽ cài đặt một **mini `liteboard.onData` runtime + ECharts + Table renderer** thực sự. Nhờ vậy, file [demo.json](file:///D:/GenerateContext-awareDashboards/demo.json) gốc và mọi dashboard do AI sinh ra đều có thể **render trực tiếp trên trình duyệt** để kiểm chứng round-trip.
2. AI **không** phải tự viết đoạn JS `echarts.init(...)` hay UUID trong `aliases`. AI chỉ xuất **Dashboard IR**; phần HTML/CSS/JS và UUID do **Widget Registry + Deterministic Compiler** đảm nhận.

---

## 2. Cấu trúc Project đề xuất (`d:\GenerateContext-awareDashboards`)

Tách biệt 3 lớp để bạn dễ học từng phần và dễ tách sang Laravel sau này:

```text
GenerateContext-awareDashboards/
├── demo.json                       # Mẫu LiteBoard DSL chuẩn dùng làm Golden Fixture
├── demo.py                         # Tệp khởi tạo ban đầu
├── pyproject.toml                  # Dependencies (pydantic, pydantic-ai, fastapi, uvicorn, pytest, jsonschema)
├── docs/
│   └── laravel_migration_notes.md  # Ghi chú map từng module Python → Laravel (Control Plane vs AI Service)
├── src/
│   ├── dashboard_core/             # [KHÔNG PHỤ THUỘC AI - CỐT LÕI XÁC ĐỊNH]
│   │   ├── schemas/
│   │   │   ├── ir.py               # Pydantic DashboardIR v1 + export ir.schema.json
│   │   │   └── dashboard.py        # Pydantic LiteBoardDSL (khớp 100% demo.json) + dashboard.schema.json
│   │   ├── registry/
│   │   │   ├── registry.py         # WidgetRegistry đọc capability metadata & template
│   │   │   └── templates/          # Tái sử dụng đúng pattern từ demo.json + mở rộng KPI/Alarm
│   │   │       ├── temperature_gauge/      (metadata.json + template.json)
│   │   │       ├── multi_metric_trend/     (metadata.json + template.json)
│   │   │       ├── device_table/           (metadata.json + template.json)
│   │   │       ├── kpi_card/               (metadata.json + template.json)
│   │   │       └── alarm_list/             (metadata.json + template.json)
│   │   ├── compiler/
│   │   │   ├── resolvers.py        # AliasResolver, MetricResolver, WidgetResolver
│   │   │   ├── series_builder.py   # Sinh series (inputs, expr, label, conversion như bar→psi)
│   │   │   ├── layout_engine.py    # Xếp lưới 24 cột (x, y, w, h), chống chồng lấn
│   │   │   ├── settings_builder.py # Inject html/css/js/page_size từ template
│   │   │   └── compiler.py         # DashboardCompiler pipeline 9 bước
│   │   └── validator/
│   │       ├── structural.py       # JSON Schema validation cho IR & LiteBoard DSL
│   │       ├── semantic.py         # Khớp profile/metric/data_mode/constraints
│   │       └── permission.py       # Kiểm tra quyền tenant (org_id)
│   │
│   ├── ai_dashboard/               # [TRÍ TUỆ & ĐIỀU PHỐI - PYDANTIC AI]
│   │   ├── context/
│   │   │   ├── store.py            # MockIoTStore (Spindles, Compressors khớp UUID demo.json + multi-tenant)
│   │   │   ├── services.py         # Device, Profile, Telemetry, Alarm Context Services
│   │   │   └── snapshot.py         # ContextSnapshot bất biến theo generation_id
│   │   ├── tools/
│   │   │   └── context_tools.py    # 8 Function Calling tools cho pydantic-ai
│   │   ├── recommendation/
│   │   │   ├── rules.py            # RuleRegistry (semantic_type + data_mode + scope → candidates)
│   │   │   └── engine.py           # ScoringEngine (ưu tiên thiết bị có alarm/bất thường)
│   │   ├── llm/
│   │   │   ├── provider.py         # Provider abstraction trên pydantic-ai
│   │   │   ├── schemas.py          # DashboardIntent, PlannerOutput (IR hoặc Clarification/Refusal), EvaluationResult
│   │   │   └── prompts/            # system.md, planner.md, editor.md
│   │   ├── orchestrator/
│   │   │   ├── state.py            # State machine (CREATED → ... → PREVIEW_READY → APPROVED → SAVED)
│   │   │   ├── workflow.py         # DashboardOrchestrator + Bounded Self-Repair Loop (max 2 vòng)
│   │   │   └── evaluator.py        # DashboardEvaluator
│   │   ├── sessions/
│   │   │   └── repository.py       # Lưu Draft, Snapshot, Tool Trace, Usage, Versions (SQLite)
│   │   └── mcp_adapter/            # (Giai đoạn mở rộng) Bọc Context Services thành MCP Server
│   │
│   └── demo_app/                   # [FASTAPI + WEB UI PREVIEW]
│       ├── api.py                  # REST API (/generate, /edit, /approve, /save, /render-data)
│       └── static/                 # UI 3 cột: Prompt + Live LiteBoard Preview (ECharts) + Debug Inspector
│
├── tests/
│   ├── unit/                       # Compiler, Layout, Registry, Validators, Golden test khớp demo.json
│   ├── integration/                # Orchestrator với TestModel/FunctionModel (0 token)
│   ├── roundtrip/                  # IR → Compile → Schema → Render payload
│   └── evals/                      # TC01–TC11 + so sánh Baseline A / B / Proposed C
└── scripts/
    └── run_benchmark.py            # Chạy nghiệm thu & xuất báo cáo metrics
```

---

## 3. Lộ trình học & triển khai từng bước (Step-by-Step cho Newbie)

Mỗi bước dưới đây đều nhỏ gọn, có **mục tiêu học tập** và **cách tự chạy kiểm chứng** ngay sau khi xong:

### Bước 1 — Milestone 1A: Chuẩn hóa LiteBoard DSL & Seed Data (`dashboard_core/schemas` + `context/store.py`)
- **Bạn sẽ học**: Cách dùng `Pydantic v2` để mô hình hóa một JSON DSL thực tế và đảm bảo dữ liệu đầu ra chặt chẽ kiểu dữ liệu.
- **Việc cần làm**:
  - Viết `LiteBoardDashboard` schema khớp 100% với [demo.json](file:///D:/GenerateContext-awareDashboards/demo.json).
  - Viết unit test đọc chính [demo.json](file:///D:/GenerateContext-awareDashboards/demo.json) vào Pydantic model để xác nhận schema khớp tuyệt đối.
  - Tạo `MockIoTStore` chứa đúng UUID của `spindles`, `spindle01`, `compressors` trong `demo.json`, kèm thêm `spindle02..04`, `compressor01..03`, semantic telemetry metadata, active alarms và một tenant thứ hai (`org_b`) để test phân quyền.

### Bước 2 — Milestone 1B: Dashboard IR & Widget Registry (`ir.py` + `registry/`)
- **Bạn sẽ học**: Khái niệm **Intermediate Representation (IR)** — tại sao ta không để AI viết JSON cuối trực tiếp, và cách thiết kế **Capability-based Widget Registry**.
- **Việc cần làm**:
  - Định nghĩa `DashboardIR` gọn nhẹ (title, timewindow, widgets với `template`, `scope`, `target`, `metrics`).
  - Tách các widget từ `demo.json` thành thư mục template (`metadata.json` + `template.json`), bổ sung thêm `kpi_card` và `alarm_list`.

### Bước 3 — Milestone 1C: Deterministic Compiler, Layout Engine & 3-Layer Validator
- **Bạn sẽ học**: Cách biến ý định (`IR`) thành sản phẩm (`LiteBoard JSON`) bằng code thuần túy 100% xác định, và cách tách biệt 3 tầng kiểm lỗi (`Structural`, `Semantic`, `Permission`).
- **Việc cần làm**:
  - Viết `Resolvers`, `SeriesBuilder`, `LayoutEngine` (xếp lưới 24 cột tự động), `DashboardCompiler`.
  - **Golden Test**: Viết 1 `DashboardIR` mô phỏng đúng nội dung của `demo.json`, chạy qua Compiler và kiểm chứng kết quả sinh ra khớp cấu trúc `demo.json`.

### Bước 4 — Milestone 2A: Context Discovery Services & Function Calling Tools
- **Bạn sẽ học**: Cơ chế **Function Calling / Tool Use** — làm sao AI tự hỏi hệ thống xem đang có thiết bị nào, profile có metric gì trước khi lập kế hoạch.
- **Việc cần làm**:
  - Xây 4 Context Services (luôn lọc theo `org_id` của user) + `ContextSnapshot`.
  - Bọc thành 8 tools cho `pydantic_ai` Agent. Viết script nhỏ để thấy AI gọi tool từng bước ra sao.

### Bước 5 — Milestone 2B: AI Orchestrator, Structured Outputs & Self-Repair Loop
- **Bạn sẽ học**: Sự kết hợp giữa **Structured Outputs** (ép AI trả đúng `DashboardIR`), **State Machine** và **Bounded Self-Repair** (khi AI lỡ chọn sai metric, Validator phản hồi để AI tự sửa tối đa 2 lần).
- **Việc cần làm**:
  - Viết `DashboardOrchestrator` với các trạng thái từ `CREATED` đến `PREVIEW_READY`.
  - Viết Integration Test dùng `TestModel`/`FunctionModel` của `pydantic_ai` (chạy không tốn tiền API) để quan sát toàn bộ vòng đời orchestrator.

### Bước 6 — Milestone 2C: FastAPI + Web UI Preview (Mini `liteboard.onData` + Debug Inspector)
- **Bạn sẽ học**: Luồng UX chuẩn cho AI product (**Draft Preview → Edit theo prompt → Approve → Save**) và cách render Custom ECharts widget từ JSON.
- **Việc cần làm**:
  - Dựng FastAPI backend + Web UI đơn giản: bên trái nhập prompt & chọn User/Tenant; ở giữa render dashboard thật bằng ECharts (`liteboard.onData`); bên phải soi `Tool Calls`, `ContextSnapshot`, `IR`, `Compiled JSON`, `Tokens/Cost`.

### Bước 7 — Milestone 3: Rule-based Recommendation, Evaluator, Benchmark & MCP Adapter
- **Bạn sẽ học**: Hybrid AI (Rule Engine + LLM), cách đánh giá chất lượng AI bằng số liệu định lượng (Benchmark TC01–TC11, so sánh Baseline A/B/C), và đóng gói `MCP Server`.

---

## 4. Nhánh kiến trúc cho Laravel (Production Migration Note)

Vì hệ thống thật của bạn dùng **Laravel (Control Plane)** + **Python (`telemetry-service`)**, các thành phần trong bản demo Python được thiết kế để chuyển sang kiến trúc production theo **2 phương án** mà không phải đập đi viết lại:

| Thành phần | Bản Demo (Python) | Khi đưa lên Laravel Production |
|---|---|---|
| **Contracts (Language-agnostic)** | `ir.schema.json`, `dashboard.schema.json`, `widget-registry/*/metadata.json` + `template.json` | **Dùng lại nguyên vẹn 100%** (chỉ là file JSON chuẩn dùng chung giữa Python & PHP). |
| **Dashboard Core** (`Compiler`, `Resolvers`, `LayoutEngine`, `Validators`) | `src/dashboard_core/` | **Port 1-1 sang Laravel** (`app/Dashboard/Compiler/`, `Validator/`, `WidgetRegistry`) vì đây là logic CRUD/business thuần PHP, gần DB PostgreSQL (`devices`, `device_profiles`, `dashboards`). |
| **Context Services** | `src/ai_dashboard/context/` | Laravel expose Internal Context API (hoặc query trực tiếp Eloquent/PostgreSQL theo `TenantScope` / Policy sẵn có); Telemetry statistics gọi `telemetry-service` Python. |
| **AI Orchestrator & LLM** | `src/ai_dashboard/` (`PydanticAI + FastAPI`) | **Khuyên dùng (Microservice)**: Giữ nguyên `ai-service` bằng Python (`FastAPI + PydanticAI`) chạy độc lập cạnh `telemetry-service`; Laravel gọi sang qua HTTP/Queue nội bộ và nhận về `DashboardIR` (rồi Laravel tự compile & check quyền trước khi lưu). *(Hoặc nếu muốn gộp vào Laravel, chỉ cần port lớp Orchestrator/Tool-loop sang PHP HTTP client).* |

Chi tiết ánh xạ từng class và payload giữa Python Demo và Laravel sẽ được ghi vào `docs/laravel_migration_notes.md` song song quá trình làm.

---

## 5. Quy trình thử nghiệm & Đánh giá (4 Tầng)

1. **Tầng 1 — Unit Tests (`tests/unit/`, 0 token)**:
   - Golden Test: `sample_ir` → `Compiler` → khớp cấu trúc [demo.json](file:///D:/GenerateContext-awareDashboards/demo.json).
   - Determinism Test: cùng `(IR, Registry, Snapshot)` chạy 5 lần ra JSON giống hệt nhau.
   - Validator Tests: bắt được metric sai profile, UUID giả, JS injection, truy cập chéo tenant `org_b`, widget đè tọa độ trên lưới 24 cột.
2. **Tầng 2 — Integration Tests (`tests/integration/`, Mocked LLM `TestModel`/`FunctionModel`)**:
   - Kiểm tra tool execution loop, cơ chế self-repair khi LLM trả lỗi semantic ở vòng 1, và cơ chế dừng an toàn khi vượt `max_repairs`.
3. **Tầng 3 — Round-Trip & Render Tests (`tests/roundtrip/`)**:
   - Kiểm tra dữ liệu mock từ `TelemetryContextService` đổ vào `liteboard.onData` của từng widget (`gauge`, `trend`, `table`, `kpi`, `alarm`) không bị rỗng hoặc lỗi format.
4. **Tầng 4 — Live LLM Benchmark (`tests/evals/`, `scripts/run_benchmark.py`)**:
   - Chạy bộ 11 test cases (**TC01–TC10** từ lộ trình gốc + **TC11** adversarial UUID/XSS).
   - Đo lường: Schema Validity (100%), Context Grounding / Zero-Hallucination (100%), Tenant Isolation (100%), First-Pass vs Repaired Success Rate, Latency, Token Usage & Cost.
   - *(Mở rộng nghiên cứu)*: Có script so sánh **Baseline A** (Direct JSON) vs **Baseline B** (Tools + Direct JSON) vs **Proposed C** (Tools + Registry + IR + Compiler).
