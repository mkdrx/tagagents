import pytest

from eval.run_eval import JUDGED_RUNS, Run, cost, without_judge
from eval.scoring import score
from eval.systems import SYSTEMS, ask
from scripts.generate_data import build_dataset
from tagagents.checks.judgment import ModelFindings
from tagagents.llm import LLMError, TransientLLMError
from tagagents.llm.base import LLMCall
from tagagents.llm.fake import FakeLLM
from tagagents.schemas import Finding
from tests.test_graph import FAST_RETRY

PLAN, EVENTS, KEY = build_dataset("dev", 7, "dev")


def as_finding(entry, issue_type=None) -> Finding:
    return Finding(
        issue_type=issue_type or getattr(entry, "issue_type", "suspicious_value"),
        event_name=entry.event_name,
        param_name=entry.param_name,
        related_event=getattr(entry, "related_event", None),
        event_ids=entry.event_ids,
        severity="low",
        evidence="",
        suggested_fix="",
    )


def test_perfect_and_empty_reports():
    perfect = score([as_finding(i) for i in KEY.issues], KEY)
    assert (perfect.exact.tp, perfect.judgment.tp) == (12, 8)
    assert perfect.exact.precision == perfect.judgment.recall == 1
    empty = score([], KEY)
    assert empty.exact.recall == 0
    assert empty.exact.precision is None
    assert len(empty.missed) == 20


def test_repeats_count_once_and_a_wrong_label_is_an_error():
    issue = next(i for i in KEY.issues if i.issue_type == "wrong_type")
    result = score([as_finding(issue)] * 3, KEY)
    assert (result.exact.tp, result.exact.fp) == (1, 0)
    result = score([as_finding(issue, "invalid_value")], KEY)
    assert (result.exact.tp, result.exact.fp, result.exact.fn) == (0, 1, 12)


def test_decoys_count_as_false_alarms():
    decoy = next(d for d in KEY.decoys if d.param_name)
    result = score([as_finding(decoy)], KEY)
    assert (result.decoys_hit, result.judgment.fp) == (1, 1)


def test_a_trap_pair_counts_only_when_both_events_are_reported():
    key = build_dataset("tune_301", 301, "tune").key
    decoy = next(d for d in key.decoys if d.related_event)
    issue = next(i for i in key.issues if i.related_event)
    swapped = as_finding(issue).model_copy(
        update={"event_name": decoy.related_event, "related_event": decoy.event_name}
    )
    assert score([swapped], key).decoys_hit == 1
    assert score([swapped], key).judgment.fp == 1
    assert score([as_finding(issue)], key).decoys_hit == 0


def test_code_only_finds_all_exact_issues_and_nothing_else():
    llm = FakeLLM()
    result = score(SYSTEMS["code_only"](PLAN, EVENTS, llm).findings, KEY)
    assert (result.exact.tp, result.exact.fp, result.judgment.tp) == (12, 0, 0)
    assert llm.calls == []


@pytest.mark.parametrize(("system", "exact_found"), [("single_llm", 0), ("code_plus_llm", 12)])
def test_baselines_make_one_call_and_survive_failure(system, exact_found):
    llm = FakeLLM()
    SYSTEMS[system](PLAN, EVENTS, llm)
    assert len(llm.calls) == 1

    def down(_):
        raise LLMError("down")

    report = SYSTEMS[system](PLAN, EVENTS, FakeLLM({ModelFindings: down}))
    assert len(report.gaps) == 1
    assert score(report.findings, KEY).exact.tp == exact_found


def test_single_llm_sees_everything_it_needs():
    llm = FakeLLM()
    SYSTEMS["single_llm"](PLAN, EVENTS, llm)
    prompt = llm.prompts[0][1]
    assert all(e.event_id in prompt for e in EVENTS)
    assert '"ad_storage":"denied"' in prompt
    assert "required_consent" in prompt


def test_baselines_retry_like_the_workflow():
    def down(_):
        raise TransientLLMError("503")

    llm = FakeLLM({ModelFindings: down})
    with pytest.raises(TransientLLMError):
        ask(llm, "p", ModelFindings, FAST_RETRY)
    assert len(llm.calls) == FAST_RETRY.max_attempts


def test_cost():
    call = LLMCall(purpose="x", input_tokens=1_000_000, output_tokens=1_000_000, seconds=1)
    assert cost([call]) == pytest.approx(2.80)


def test_archived_runs_can_be_replayed_without_the_judge():
    paths = sorted(JUDGED_RUNS.glob("*.json"))
    assert paths
    for path in paths:
        old = Run.model_validate_json(path.read_text("utf-8"))
        new = without_judge(old)
        everything = {f.key for f in old.report.findings + old.rejected_by_judge}
        kept = {f.key for f in new.report.findings}
        assert kept <= everything
        assert all(k[0] == "suspicious_value" for k in everything - kept)
        assert "JudgeOutput" not in {c.purpose for c in new.calls}
