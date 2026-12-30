"""Recording a run must capture every step and change nothing."""

from eval import run_eval
from tagagents.checks.judgment import ModelFindings
from tagagents.graph.build import run_audit
from tagagents.graph.nodes import plan_tasks
from tagagents.llm import TransientLLMError
from tagagents.llm.fake import FakeLLM
from tagagents.trace import Trace
from tests.test_graph import EVENTS, FAST_RETRY, JUDGMENT, PLAN, perfect_worker


def record(**handlers):
    llm = FakeLLM({ModelFindings: handlers.get("worker", perfect_worker)})
    trace = Trace()
    report = run_audit(PLAN, EVENTS, llm, FAST_RETRY, trace=trace)
    return report, trace, llm


def steps(trace, node):
    return [s for s in trace.steps if s.node == node]


def test_recording_changes_neither_prompts_nor_report():
    handlers = {ModelFindings: perfect_worker}
    plain = FakeLLM(handlers)
    expected = run_audit(PLAN, EVENTS, plain, FAST_RETRY)
    recorded = FakeLLM(handlers)
    assert run_audit(PLAN, EVENTS, recorded, FAST_RETRY, trace=Trace()) == expected
    # Parallel workers finish in any order, so compare without it.
    assert sorted(p for _, p in recorded.prompts) == sorted(p for _, p in plain.prompts)
    assert all(c.step is None for c in plain.calls)


def test_every_task_and_call_is_recorded():
    _, trace, llm = record()
    tasks = plan_tasks(PLAN, EVENTS)
    assert steps(trace, "planner")[0].tasks == tasks
    assert sorted(s.task.id for s in steps(trace, "worker")) == sorted(t.id for t in tasks)
    assert [s.number for s in trace.steps] == list(range(len(trace.steps)))
    assert all(0 <= s.started <= s.ended for s in trace.steps)
    for call in llm.calls:
        step = trace.steps[call.step]
        expected = {"ModelFindings": "worker", "ImpactOutput": "impact"}
        assert step.node == expected[call.purpose]
        assert step.task is None or step.task.kind != "exact"
    # Every worker call belongs to a different task, although they ran in parallel.
    worker_calls = [c.step for c in llm.calls if c.purpose == "ModelFindings"]
    assert len(set(worker_calls)) == len(worker_calls)


def test_retries_are_separate_steps():
    failures = iter([TransientLLMError("503")])

    def worker(prompt):
        if "\nlikely_duplicate:" in prompt and (exc := next(failures, None)):
            raise exc
        return perfect_worker(prompt)

    _, trace, _ = record(worker=worker)
    tries = [s for s in steps(trace, "worker") if s.task.id == "duplicates"]
    assert [(s.attempt, s.error) for s in tries] == [(1, "TransientLLMError: 503"), (2, None)]


def test_merged_and_ungrounded_claims_are_recorded():
    def worker(prompt):
        found = perfect_worker(prompt).findings
        invented = [f.model_copy(update={"event_name": "not_in_plan"}) for f in found]
        return ModelFindings(findings=found + found + invented)

    report, trace, _ = record(worker=worker)
    assert len(trace.merged) == len(JUDGMENT)
    assert all(len(repeats) == 1 for repeats in trace.merged.values())
    dropped = [f for s in trace.steps for f in s.ungrounded]
    assert len(dropped) == len(JUDGMENT)
    assert "not_in_plan" not in {f.event_name for f in report.findings}


def test_eval_saves_the_trace_and_still_reads_old_runs(monkeypatch, tmp_path):
    from types import SimpleNamespace

    def fake_client(*_, **__):
        llm = FakeLLM({ModelFindings: perfect_worker})
        llm.daily_quota_reached, llm.seconds_throttled = False, 0.0
        return llm

    monkeypatch.setattr(run_eval, "GeminiClient", fake_client)
    monkeypatch.setattr(run_eval, "RUNS", tmp_path)
    run_eval.execute("workflow", "dev", 1, SimpleNamespace(gemini_model="fake"), None)
    text = (tmp_path / "dev-workflow-1.json").read_text("utf-8")
    run = run_eval.Run.model_validate_json(text)
    assert run.trace.steps[0].node == "planner"
    assert all(c.step is not None for c in run.calls)

    old = run.model_dump(mode="json", exclude={"trace": True, "calls": {"__all__": {"step"}}})
    assert run_eval.Run.model_validate(old).trace is None


def test_gemini_calls_and_quota_waits_land_in_their_step():
    from tests.test_gemini import client

    llm = client('{"findings": [], "impacts": []}')
    llm._limiter = type("Limiter", (), {"acquire": lambda self: 1.5})()
    trace = Trace()
    run_audit(PLAN, EVENTS, llm, FAST_RETRY, trace=trace)
    calling = {c.step for c in llm.calls}
    assert len(calling) == len(llm.calls) > 1
    assert {s.number for s in trace.steps if s.throttled == 1.5} == calling
