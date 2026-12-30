"""Run the comparison and write `eval/results_<split>.md`.

    uv run python -m eval.run_eval                 # all final datasets, 3 repeats
    uv run python -m eval.run_eval --split dev     # for tuning
    uv run python -m eval.run_eval --report-only   # rebuild the tables, no API calls

Every run is saved to its own file in `eval/runs/`, and finished runs are skipped. Delete the
folder to start again.
"""

import argparse
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median
from typing import Any

from pydantic import BaseModel, model_validator

from eval.answer_key import AnswerKey
from eval.scoring import Counts, score
from eval.systems import SYSTEMS
from tagagents.checks.judgment import drop_repeats_of_exact
from tagagents.cli import load
from tagagents.config import Settings
from tagagents.graph.build import run_audit
from tagagents.llm.base import LLMCall
from tagagents.llm.gemini import GeminiClient
from tagagents.llm.limiter import RateLimiter
from tagagents.schemas import AuditReport, Finding
from tagagents.trace import Trace

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "eval" / "runs"
# Workflow runs from when it still had a judge step, which was removed because it did not help.
JUDGED_RUNS = ROOT / "eval" / "runs_with_judge"
WITH_JUDGE, REPLAYED = "workflow_with_judge", "workflow_replayed"
# gemini-3.5-flash-lite, paid tier, USD per 1M tokens, checked 2026-12-28.
INPUT_PRICE, OUTPUT_PRICE = 0.30, 2.50
# Calls to leave room for before starting a dataset: about 10 for the workflow, plus one per
# baseline and some spare for re-checks and retries.
CALLS_PER_DATASET = 13


REPLAY_NOTE = (
    f"`{WITH_JUDGE}` is the earlier workflow, with a judge that could reject findings. "
    f"`{REPLAYED}` applies the current code to the worker answers recorded in those same runs: "
    "no judge, and suspicious values that repeat an exact finding are dropped. Its cost and time "
    "leave out the judge calls.\n\n"
)


class DailyQuotaReached(Exception):
    """Stops the evaluation. A run cut short by the quota says nothing about the system."""


class Run(BaseModel):
    system: str
    dataset: str
    repeat: int
    model: str
    seconds: float
    seconds_throttled: float
    calls: list[LLMCall]
    report: AuditReport
    trace: Trace | None = None  # workflow only, and not in runs from before it was added
    rejected_by_judge: list[Finding] = []  # only in the archived runs

    @model_validator(mode="before")
    @classmethod
    def _read_old_reports(cls, data: Any) -> Any:
        """Runs saved before the judge was removed have fields that reports no longer have."""
        if not (isinstance(data, dict) and isinstance(data.get("report"), dict)):
            return data

        def clean(value: Any) -> Any:
            """Remove `status` from every finding, in the report and in the trace."""
            if isinstance(value, list):
                return [clean(v) for v in value]
            if isinstance(value, dict):
                old = "status" if "issue_type" in value else None
                return {k: clean(v) for k, v in value.items() if k != old}
            return value

        data = clean(data)
        report = data["report"]
        report.pop("recheck_rounds", None)
        rejected = [r["finding"] for r in report.pop("rejected", [])]
        return {"rejected_by_judge": rejected, **data}


def cost(calls: list[LLMCall]) -> float:
    return sum(c.input_tokens * INPUT_PRICE + c.output_tokens * OUTPUT_PRICE for c in calls) / 1e6


def load_key(dataset: str) -> AnswerKey:
    path = ROOT / "eval" / "answer_keys" / f"{dataset}.json"
    return AnswerKey.model_validate_json(path.read_text("utf-8"))


def execute(
    system: str, dataset: str, repeat: int, settings: Settings, limiter: RateLimiter
) -> None:
    path = RUNS / f"{dataset}-{system}-{repeat}.json"
    folder = ROOT / "data" / dataset
    plan, events = load(folder / "plan.json", folder / "events.json")
    llm = GeminiClient(settings, limiter=limiter)
    started = time.perf_counter()
    trace = Trace() if system == "workflow" else None
    if trace:
        report = run_audit(plan, events, llm, trace=trace)
    else:
        report = SYSTEMS[system](plan, events, llm)
    if llm.daily_quota_reached:
        raise DailyQuotaReached
    run = Run(
        system=system,
        dataset=dataset,
        repeat=repeat,
        model=settings.gemini_model,
        seconds=time.perf_counter() - started,
        seconds_throttled=llm.seconds_throttled,
        calls=llm.calls,
        report=report,
        trace=trace,
    )
    path.write_text(run.model_dump_json(indent=1) + "\n", encoding="utf-8", newline="\n")
    print(
        f"{path.stem}: {run.seconds:.1f}s, {len(run.calls)} calls, {len(report.gaps)} gaps",
        flush=True,
    )


def run_all(datasets: list[str], repeats: int) -> None:
    settings = Settings()
    limiter = RateLimiter(settings.gemini_rpm)
    for repeat in range(1, repeats + 1):
        for dataset in datasets:
            pending = [
                system
                for system in SYSTEMS
                if not (RUNS / f"{dataset}-{system}-{repeat}.json").exists()
                and (system != "code_only" or repeat == 1)  # deterministic: once is enough
            ]
            if not pending:
                continue
            limiter.wait_for_room(CALLS_PER_DATASET)
            with ThreadPoolExecutor(len(pending)) as pool:
                jobs = [
                    pool.submit(execute, system, dataset, repeat, settings, limiter)
                    for system in pending
                ]
            for job in jobs:
                job.result()


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def results_markdown(runs: list[Run]) -> str:
    quality = [
        "| System | Runs | Precision | Recall | Exact recall | Judgment precision "
        "| Judgment recall | Traps hit |",
        "|---|---|---|---|---|---|---|---|",
    ]
    price = [
        "| System | Calls | Input tokens | Output tokens | Cost per audit | Median time "
        "| Slowest | Failed runs |",
        "|---|---|---|---|---|---|---|---|",
    ]
    details = []
    for system in [*SYSTEMS, WITH_JUDGE, REPLAYED]:
        group = [r for r in runs if r.system == system]
        if not group:
            continue
        n = len(group)
        scores = [score(r.report.findings, load_key(r.dataset)) for r in group]
        exact = sum((s.exact for s in scores), Counts())
        judged = sum((s.judgment for s in scores), Counts())
        total = exact + judged
        quality.append(
            f"| {system} | {n} | {_pct(total.precision)} | {_pct(total.recall)} "
            f"| {_pct(exact.recall)} | {_pct(judged.precision)} | {_pct(judged.recall)} "
            f"| {sum(s.decoys_hit for s in scores)}/{sum(s.decoys_total for s in scores)} |"
        )
        # A failed call costs nothing, so failed runs would make a system look cheap.
        done = [r for r in group if is_complete(r)]
        calls = [c for r in done for c in r.calls]
        n = max(len(done), 1)
        # Waiting for the free-tier quota says nothing about the system, so skip those runs.
        times = [r.seconds for r in done if not r.seconds_throttled] or [float("nan")]
        price.append(
            f"| {system} | {len(calls) / n:.1f} | {sum(c.input_tokens for c in calls) / n:,.0f} "
            f"| {sum(c.output_tokens for c in calls) / n:,.0f} | ${cost(calls) / n:.4f} "
            f"| {median(times):.1f} s | {max(times):.1f} s "
            f"| {len(group) - len(done)} |"
        )
        details += [f"### {system}", ""]
        for label, field in (("Missed", "missed"), ("False alarms", "false_alarms")):
            # The evidence wording varies between repeats, so group without it.
            entries = Counter(
                f"{run.dataset}: {item.split(':')[0]}"
                for run, s in zip(group, scores, strict=True)
                for item in getattr(s, field)
            )
            details += [f"{label}: {entries.total()} in {len(group)} runs", ""]
            details += [f"- {name} (x{count})" for name, count in sorted(entries.items())]
            details.append("")
    sections = [
        "## Quality\n\n" + "\n".join(quality),
        complete_runs_table(runs),
        "## Cost and time (runs without API failures)\n\n" + "\n".join(price),
        "## Errors by system\n\n" + "\n".join(details),
    ]
    return "\n\n".join(sections).rstrip() + "\n"


def is_complete(run: Run) -> bool:
    """True when no scored part failed. The impact step only adds text, so it does not count."""
    return all(gap.task_id == "impact" for gap in run.report.gaps)


def complete_runs_table(runs: list[Run]) -> str:
    """Judgment quality without API failures."""
    complete = [r for r in runs if is_complete(r)]
    rows = {
        system: [(r, r.report.findings) for r in complete if r.system == system]
        for system in ("single_llm", "code_plus_llm", "workflow", WITH_JUDGE, REPLAYED)
    }
    lines = [
        "## Judgment issues, runs without API failures only",
        "",
        "| System | Complete runs | Found | Missed | False alarms | Precision | Recall |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, group in rows.items():
        if not group:
            continue
        c = sum((score(found, load_key(r.dataset)).judgment for r, found in group), Counts())
        lines.append(
            f"| {name} | {len(group)} | {c.tp} | {c.fn} | {c.fp} "
            f"| {_pct(c.precision)} | {_pct(c.recall)} |"
        )
    return "\n".join(lines)


def without_judge(run: Run) -> Run:
    """What the current workflow reports from the same worker answers as a run with the judge."""
    findings = drop_repeats_of_exact(run.report.findings + run.rejected_by_judge)
    judge_calls = [c for c in run.calls if c.purpose == "JudgeOutput"]
    gaps = [g for g in run.report.gaps if g.task_id != "judge"]
    return run.model_copy(
        update={
            "system": REPLAYED,
            "seconds": run.seconds - sum(c.seconds for c in judge_calls),
            "calls": [c for c in run.calls if c.purpose != "JudgeOutput"],
            "report": run.report.model_copy(update={"findings": findings, "gaps": gaps}),
            "rejected_by_judge": [],
        }
    )


def load_runs() -> list[Run]:
    def read(folder: Path) -> list[Run]:
        return [
            Run.model_validate_json(p.read_text("utf-8")) for p in sorted(folder.glob("*.json"))
        ]

    judged = [r.model_copy(update={"system": WITH_JUDGE}) for r in read(JUDGED_RUNS)]
    return read(RUNS) + judged + [without_judge(r) for r in judged]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--split", choices=["dev", "test", "final", "tune", "hard"], default="final"
    )
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()

    RUNS.mkdir(exist_ok=True)
    datasets = sorted(p.name for p in (ROOT / "data").iterdir() if p.name.startswith(args.split))
    if not args.report_only:
        try:
            run_all(datasets, args.repeats)
        except DailyQuotaReached:
            print("Daily quota reached. Finished runs are saved: run again tomorrow.")

    runs = load_runs()
    runs = [r for r in runs if r.dataset in datasets]
    body = results_markdown(runs)
    if args.split != "dev":
        models = ", ".join(sorted({r.model for r in runs}))
        header = f"# Evaluation results\n\nModel: {models}. Datasets: {', '.join(datasets)}.\n\n"
        if any(r.system == REPLAYED for r in runs):
            header += REPLAY_NOTE
        path = ROOT / "eval" / f"results_{args.split}.md"
        path.write_text(header + body, encoding="utf-8", newline="\n")
    print(body)


if __name__ == "__main__":
    main()
