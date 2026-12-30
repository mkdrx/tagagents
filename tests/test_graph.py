import sys
import threading

import pytest
from langgraph.types import RetryPolicy

from scripts.generate_data import build_dataset
from tagagents.checks.judgment import ModelFinding, ModelFindings
from tagagents.graph.build import DEFAULT_RETRY, run_audit
from tagagents.graph.nodes import ImpactOutput, plan_tasks
from tagagents.llm import BadOutputError, LLMError, TransientLLMError
from tagagents.llm.fake import FakeLLM

PLAN, EVENTS, KEY = build_dataset("dev", 7, "dev")
FAST_RETRY = DEFAULT_RETRY._replace(initial_interval=0.001)
EXACT = {i.key for i in KEY.issues if i.issue_type.is_exact}
JUDGMENT = {i.key for i in KEY.issues if not i.issue_type.is_exact}


def perfect_worker(prompt: str) -> ModelFindings:
    """Finds every planted judgment issue that the task's prompt covers."""
    return ModelFindings(
        findings=[
            ModelFinding(
                **i.model_dump(include={"issue_type", "event_name", "param_name", "related_event"}),
                event_ids=i.event_ids,
                severity="medium",
                evidence="e",
                suggested_fix="f",
            )
            for i in KEY.issues
            if f"\n{i.issue_type.value}:" in prompt and f"\n- {i.event_name}:" in prompt
        ]
    )


def audit(**handlers):
    llm = FakeLLM(
        {
            ModelFindings: handlers.get("worker", perfect_worker),
            ImpactOutput: handlers.get("impact", lambda _: ImpactOutput()),
        }
    )
    return run_audit(PLAN, EVENTS, llm, FAST_RETRY), llm


def keys(report):
    return {f.key for f in report.findings}


def test_planner_covers_every_event_with_every_check():
    tasks = plan_tasks(PLAN, EVENTS)
    planned = {e.name for e in PLAN.events}
    covered = {}
    for task in tasks:
        covered.setdefault(task.kind, []).extend(task.event_names)
    assert set(covered["exact"]) == planned | {e.event_name for e in EVENTS}
    for kind in ("naming", "duplicates", "values"):
        assert sorted(covered[kind]) == sorted(planned)
    assert len({t.id for t in tasks}) == len(tasks)


def test_perfect_model_gives_the_answer_key():
    report, llm = audit()
    assert keys(report) == EXACT | JUDGMENT
    assert report.gaps == []
    assert llm.count(ImpactOutput) == 1


def test_workers_run_in_parallel():
    # Passes only if several workers are inside the model call at the same time.
    barrier = threading.Barrier(4, timeout=10)

    def worker(prompt):
        if "\nsuspicious_value:" in prompt:
            barrier.wait()
        return perfect_worker(prompt)

    report, _ = audit(worker=worker)
    assert report.gaps == []


def test_repeated_findings_are_merged():
    def worker(prompt):
        once = perfect_worker(prompt).findings
        return ModelFindings(findings=once + once)

    report, _ = audit(worker=worker)
    assert len(report.findings) == len(keys(report)) == 20


def test_suspicious_values_that_repeat_an_exact_finding_are_dropped():
    exact = next(i for i in KEY.issues if i.issue_type == "wrong_type")

    def worker(prompt):
        answer = perfect_worker(prompt)
        if "\nsuspicious_value:" in prompt and f"\n- {exact.event_name}:" in prompt:
            repeat = ModelFinding(
                issue_type="suspicious_value",
                event_name=exact.event_name,
                param_name=exact.param_name,
                event_ids=exact.event_ids,
                severity="medium",
                evidence="number sent as text",
                suggested_fix="f",
            )
            answer.findings.append(repeat)
        return answer

    report, llm = audit(worker=worker)
    assert keys(report) == EXACT | JUDGMENT
    impact = next(p for schema, p in llm.prompts if schema is ImpactOutput)
    assert "number sent as text" not in impact


@pytest.mark.parametrize("error", [TransientLLMError("429"), BadOutputError("not json")])
def test_failed_worker_is_retried(error):
    failures = iter([error, error])

    def worker(prompt):
        if "\nlikely_duplicate:" in prompt and (exc := next(failures, None)):
            raise exc
        return perfect_worker(prompt)

    report, _ = audit(worker=worker)
    assert report.gaps == []
    assert keys(report) == EXACT | JUDGMENT


@pytest.mark.parametrize(("error", "attempts"), [(TransientLLMError, 3), (LLMError, 1)])
def test_worker_that_keeps_failing_becomes_a_gap(error, attempts):
    tries = []

    def worker(prompt):
        if "\nlikely_duplicate:" in prompt:
            tries.append(1)
            raise error("down")
        return perfect_worker(prompt)

    report, llm = audit(worker=worker)
    assert len(tries) == attempts
    [gap] = report.gaps
    assert (gap.task_id, gap.attempts) == ("duplicates", attempts)
    assert "down" in gap.error
    # Everything else is still reported, and the impact step ran once with all of it.
    lost = {k for k in JUDGMENT if k[0] == "likely_duplicate"}
    assert keys(report) == (EXACT | JUDGMENT) - lost
    assert llm.count(ImpactOutput) == 1


def test_model_fully_down_still_reports_exact_issues():
    def down(_):
        raise LLMError("invalid key")

    report, _ = audit(worker=down, impact=down)
    assert keys(report) == EXACT
    assert {"duplicates", "naming:1", "values:1", "impact"} <= {g.task_id for g in report.gaps}


def test_impact_prompt_explains_consent():
    _, llm = audit()
    prompt = next(p for schema, p in llm.prompts if schema is ImpactOutput)
    assert "privacy and legal risk" in prompt
    assert "consent_violation" in prompt.split("ISSUES\n")[1]


def test_retry_policy_ignores_programming_errors():
    assert ValueError not in DEFAULT_RETRY.retry_on
    assert isinstance(DEFAULT_RETRY, RetryPolicy)


_opened: list[str] = []
_watching = False


def _hook(event, args):
    if _watching and event == "open":
        _opened.append(str(args[0]))


def test_workflow_never_opens_the_answer_key(monkeypatch, capsys):
    """Runs the real CLI with a fake model and records every file it opens."""
    global _watching
    from tagagents import cli

    monkeypatch.setattr(cli, "Settings", lambda: None)
    monkeypatch.setattr(cli, "GeminiClient", lambda _: FakeLLM())
    monkeypatch.setattr(sys, "argv", ["tagagents", "data/dev/plan.json", "data/dev/events.json"])
    sys.addaudithook(_hook)
    _watching = True
    try:
        cli.main()
    finally:
        _watching = False
    assert any("plan.json" in p for p in _opened)  # the hook works
    assert not any("answer_keys" in p for p in _opened)
    assert "## Issues" in capsys.readouterr().out
