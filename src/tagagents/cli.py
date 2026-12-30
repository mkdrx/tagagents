"""Command line: `tagagents plan.json events.json [--json report.json]`."""

import argparse
import sys
from pathlib import Path

from pydantic import TypeAdapter

from tagagents.config import Settings
from tagagents.graph.build import run_audit
from tagagents.llm.gemini import GeminiClient
from tagagents.render import to_markdown
from tagagents.schemas import Event, TrackingPlan


def load(plan_path: Path, events_path: Path) -> tuple[TrackingPlan, list[Event]]:
    plan = TrackingPlan.model_validate_json(plan_path.read_text("utf-8"))
    events = TypeAdapter(list[Event]).validate_json(events_path.read_text("utf-8"))
    return plan, events


def main() -> None:
    parser = argparse.ArgumentParser(prog="tagagents", description="Audit a tracking plan.")
    parser.add_argument("plan", type=Path)
    parser.add_argument("events", type=Path)
    parser.add_argument("--json", type=Path, help="also save the report as JSON")
    args = parser.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to a legacy encoding
    plan, events = load(args.plan, args.events)
    report = run_audit(plan, events, GeminiClient(Settings()))
    if args.json:
        args.json.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(to_markdown(report))


if __name__ == "__main__":
    main()
