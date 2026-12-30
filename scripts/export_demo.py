"""Turn recorded runs into the JSON files the demo site replays.

    uv run python -m scripts.export_demo

Nothing is written by hand: every number and text on the site comes from `eval/runs/`,
`eval/runs_with_judge/`, the datasets and their answer keys. No API calls.
"""

import json
import shutil
from pathlib import Path
from statistics import median
from typing import Any

from eval.run_eval import (
    INPUT_PRICE,
    JUDGED_RUNS,
    OUTPUT_PRICE,
    REPLAYED,
    ROOT,
    WITH_JUDGE,
    Run,
    cost,
    is_complete,
    load_key,
    load_runs,
)
from eval.scoring import Counts, score
from tagagents.cli import load
from tagagents.llm.base import LLMCall
from tagagents.schemas import Event, Finding, IssueKey, TrackingPlan

OUT = ROOT / "demo" / "public" / "data"
RAW_FILES = ["plan.json", "events.json"]
SPLITS = {"final": "Standard", "hard": "Harder"}
SYSTEMS = ["code_only", "single_llm", "code_plus_llm", REPLAYED, WITH_JUDGE, "workflow"]


def split_of(dataset: str) -> str:
    return dataset.split("_")[0]


def usage(calls: list[LLMCall]) -> dict[str, Any]:
    return {
        "calls": len(calls),
        "inputTokens": sum(c.input_tokens for c in calls),
        "outputTokens": sum(c.output_tokens for c in calls),
        "cost": cost(calls),
    }


def issue(finding: Finding, planted: set[IssueKey]) -> dict[str, Any]:
    return {
        "type": finding.issue_type.value,
        "byCode": finding.issue_type.is_exact,
        "event": finding.event_name,
        "param": finding.param_name,
        "related": finding.related_event,
        "severity": finding.severity.value,
        "evidence": finding.evidence,
        "fix": finding.suggested_fix,
        "impact": finding.business_impact,
        "eventIds": finding.event_ids,
        "inAnswerKey": finding.key in planted,
    }


def replay(run: Run, plan: TrackingPlan, events: list[Event]) -> dict[str, Any]:
    """The run step by step. Issues are numbered in the order they were found."""
    planted = {i.key for i in load_key(run.dataset).issues}
    reported = {f.key: f for f in run.report.findings}
    numbers: dict[IssueKey, int] = {}
    issues, steps = [], []
    for step in run.trace.steps:
        found = []
        for candidate in step.candidates:
            key = candidate.finding.key
            if key in numbers:
                continue  # a repeat, merged into the first one
            numbers[key] = len(issues)
            found.append(len(issues))
            entry = issue(reported.get(key, candidate.finding), planted)
            # Not in the report: it repeated something the exact checks had already found.
            issues.append({**entry, "dropped": key not in reported})
        steps.append(
            {
                "node": step.node,
                "task": step.task and step.task.id,
                "kind": step.task and step.task.kind.value,
                "events": step.task.event_names if step.task else [],
                "attempt": step.attempt,
                "started": step.started,
                "ended": step.ended,
                "error": step.error,
                "issues": found,
                **usage([c for c in run.calls if c.step == step.number]),
            }
        )
    assert reported.keys() <= numbers.keys(), f"{run.dataset}: a reported issue has no step"
    return {
        "seconds": run.seconds,
        **usage(run.calls),
        "eventCount": len(events),
        "plannedCount": len(plan.events),
        "steps": steps,
        "issues": issues,
    }


def comparison(dataset: str, runs: dict[str, Run]) -> dict[str, Any]:
    key = load_key(dataset)
    planted = {i.key for i in key.issues}
    found = {name: {f.key for f in run.report.findings} for name, run in runs.items()}
    systems = {}
    for name, run in runs.items():
        wrong = {f.key: f for f in run.report.findings if f.key not in planted}
        systems[name] = {
            "repeat": run.repeat,
            "seconds": run.seconds,
            **usage(run.calls),
            "found": len(planted & found[name]),
            "wrong": [issue(f, planted) for f in wrong.values()],
        }
    return {
        "systems": systems,
        "planted": [
            {
                "type": i.issue_type.value,
                "byCode": i.issue_type.is_exact,
                "event": i.event_name,
                "param": i.param_name,
                "related": i.related_event,
                "note": i.note,
                "eventIds": i.event_ids,
                "foundBy": [name for name in runs if i.key in found[name]],
            }
            for i in key.issues
        ],
    }


def dataset_file(dataset: str, runs: list[Run]) -> dict[str, Any] | None:
    """None when no recording is complete: a replay with a failed part would mislead."""

    def first_complete(system: str) -> Run | None:
        group = [r for r in runs if r.dataset == dataset and r.system == system]
        return next((r for r in sorted(group, key=lambda r: r.repeat) if not r.report.gaps), None)

    workflow, single = first_complete("workflow"), first_complete("single_llm")
    if workflow is None or single is None or workflow.trace is None:
        return None
    folder = ROOT / "data" / dataset
    plan, events = load(folder / "plan.json", folder / "events.json")
    data = {
        "id": dataset,
        "model": workflow.model,
        "run": replay(workflow, plan, events),
        "compare": comparison(dataset, {"single_llm": single, "workflow": workflow}),
        "plan": [s.model_dump(mode="json") for s in plan.events],
    }
    shown = {
        i for x in [*data["run"]["issues"], *data["compare"]["planted"]] for i in x["eventIds"]
    }
    data["events"] = {e.event_id: e.model_dump(mode="json") for e in events if e.event_id in shown}
    return data


def summary(group: list[Run]) -> dict[str, Any]:
    scores = [score(r.report.findings, load_key(r.dataset)) for r in group]
    judged = sum((s.judgment for s in scores), Counts())
    total = sum((s.exact for s in scores), judged)
    done = [r for r in group if is_complete(r)]
    times = [r.seconds for r in done if not r.seconds_throttled]
    return {
        "runs": len(group),
        "failedRuns": len(group) - len(done),
        "precision": total.precision,
        "recall": total.recall,
        "judgmentPrecision": judged.precision,
        "judgmentRecall": judged.recall,
        "falseAlarms": total.fp,
        "trapsHit": sum(s.decoys_hit for s in scores),
        "traps": sum(s.decoys_total for s in scores),
        "cost": cost([c for r in done for c in r.calls]) / len(done) if done else None,
        "seconds": median(times) if times else None,
    }


def benchmark(runs: list[Run]) -> list[dict[str, Any]]:
    result = []
    for split, label in SPLITS.items():
        mine = [r for r in runs if split_of(r.dataset) == split]
        datasets = sorted({r.dataset for r in mine})
        result.append(
            {
                "id": split,
                "label": label,
                "systems": {s: summary([r for r in mine if r.system == s]) for s in SYSTEMS},
                "datasets": {
                    d: {
                        s: summary([r for r in mine if r.system == s and r.dataset == d])
                        for s in SYSTEMS
                    }
                    for d in datasets
                },
            }
        )
    return result


def judge_story() -> dict[str, Any]:
    """Every rejection the judge made in the evaluation runs, right or wrong."""
    audits, rejections, calls = 0, [], []
    for path in sorted(JUDGED_RUNS.glob("*.json")):
        raw = json.loads(path.read_text("utf-8"))
        if raw["dataset"].split("_")[0] not in ("test", *SPLITS):
            continue
        audits += 1
        run = Run.model_validate(raw)
        planted = {i.key for i in load_key(run.dataset).issues}
        calls += [c for c in run.calls if c.purpose == "JudgeOutput"]
        for finding, entry in zip(run.rejected_by_judge, raw["report"]["rejected"], strict=True):
            rejections.append(
                {"dataset": run.dataset, **issue(finding, planted), "reason": entry["reason"]}
            )
    return {"audits": audits, "costPerAudit": cost(calls) / audits, "rejections": rejections}


def build() -> dict[str, Any]:
    """File name -> content."""
    runs = load_runs()
    names = sorted(p.name for p in (ROOT / "data").iterdir() if split_of(p.name) in SPLITS)
    files = {name: data for name in names if (data := dataset_file(name, runs))}
    index = {
        "datasets": [
            {
                "id": name,
                "group": SPLITS[split_of(name)],
                "label": name.split("_")[1],
                "events": data["run"]["eventCount"],
            }
            for name, data in files.items()
        ],
        "notReplayed": [n for n in names if n not in files],
        "models": sorted({r.model for r in runs}),
        "prices": {"input": INPUT_PRICE, "output": OUTPUT_PRICE},
        "benchmark": benchmark(runs),
        "judge": judge_story(),
    }
    return {"index": index, **files}


def write(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in build().items():
        text = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
        (folder / f"{name}.json").write_text(text + "\n", encoding="utf-8", newline="\n")
        print(f"{name}.json: {len(text) / 1024:.0f} KB")
        if name != "index":
            # The audited files, unchanged, for the "View data" panel.
            raw = folder / "raw" / name
            raw.mkdir(parents=True, exist_ok=True)
            for file in RAW_FILES:
                shutil.copyfile(ROOT / "data" / name / file, raw / file)


if __name__ == "__main__":
    write(OUT)
