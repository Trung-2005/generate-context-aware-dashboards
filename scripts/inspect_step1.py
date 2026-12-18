"""Quick interactive walkthrough script for Step 1 (Milestone 1A).

Run with:
    D:\\Conda\\envs\\gendsbcontext\\python.exe scripts/inspect_step1.py
"""

from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console
from rich.table import Table

from ai_dashboard.context import MockIoTStore
from dashboard_core.schemas import LiteBoardDashboard, export_dashboard_json_schema

console = Console()
REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    console.rule("[bold cyan]Step 1 Inspection: LiteBoard DSL & MockIoTStore")

    # 1. Validate real demo.json
    raw = json.loads((REPO_ROOT / "demo.json").read_text(encoding="utf-8"))
    dashboard = LiteBoardDashboard.model_validate(raw)
    console.print(
        f"[green]OK[/green] Validated [bold]demo.json[/bold]: "
        f"schema_version={dashboard.schema_version}, "
        f"aliases={list(dashboard.aliases.keys())}, "
        f"widgets={len(dashboard.widgets)}"
    )

    # 2. Export JSON Schema (reusable by Laravel / PHP validators)
    schema = export_dashboard_json_schema()
    schema_out = REPO_ROOT / "src" / "dashboard_core" / "schemas" / "dashboard.schema.json"
    schema_out.write_text(json.dumps(schema, indent=2, ensure_ascii=False), encoding="utf-8")
    console.print(f"[green]OK[/green] Exported JSON Schema -> [bold]{schema_out.relative_to(REPO_ROOT)}[/bold]")

    # 3. Inspect MockIoTStore
    store = MockIoTStore()
    table = Table(title="Seeded Devices in MockIoTStore")
    table.add_column("Tenant", style="magenta")
    table.add_column("Alias", style="cyan")
    table.add_column("Profile")
    table.add_column("Status")
    table.add_column("Latest Telemetry")

    for d in store.devices.values():
        latest = store.latest_telemetry.get(d.alias, {})
        table.add_row(d.org_id, d.alias, d.profile_alias, d.status, json.dumps(latest))

    console.print(table)
    console.print(f"Active alarms seeded: [bold yellow]{len(store.alarms)}[/bold yellow]")


if __name__ == "__main__":
    main()
