import pytest

from scripts.generate_data import build_dataset
from tagagents.checks.judgment import drop_repeats_of_exact, ground
from tagagents.schemas import Finding, IssueType

PLAN, EVENTS, _ = build_dataset("dev", 7, "dev")
SEARCHES = [e.event_id for e in EVENTS if e.event_name == "search"]
ALL = {IssueType.UNCLEAR_NAMING, IssueType.LIKELY_DUPLICATE, IssueType.SUSPICIOUS_VALUE}


def finding(issue_type, event="search", param=None, related=None, ids=()):
    return Finding(
        issue_type=issue_type,
        event_name=event,
        param_name=param,
        related_event=related,
        event_ids=list(ids),
        severity="low",
        evidence="",
        suggested_fix="",
    )


@pytest.mark.parametrize(
    "claim",
    [
        finding("unclear_naming", event="invented_event"),
        finding("unclear_naming", param="invented_param"),
        finding("likely_duplicate"),
        finding("likely_duplicate", related="search"),
        finding("likely_duplicate", related="invented_event"),
        finding("suspicious_value", param="search_term", ids=["evt_9999"]),
        finding("suspicious_value", ids=SEARCHES[:1]),
        finding("suspicious_value", event="login", param="method", ids=SEARCHES[:1]),
        finding("missing_parameter", param="search_term", ids=SEARCHES[:1]),
    ],
)
def test_claims_about_things_that_do_not_exist_are_dropped(claim):
    assert ground(claim, ALL, PLAN, EVENTS) is None


def test_real_event_ids_are_kept_and_invented_ones_removed():
    claim = finding("suspicious_value", param="search_term", ids=[SEARCHES[0], "evt_9999"])
    assert ground(claim, ALL, PLAN, EVENTS).event_ids == [SEARCHES[0]]


def test_only_the_events_code_already_reported_are_dropped():
    exact = finding("wrong_type", param="results_count", ids=["evt_1"])
    repeat = finding("suspicious_value", param="results_count", ids=["evt_1"])
    mixed = finding("suspicious_value", param="results_count", ids=["evt_1", "evt_2"])
    other = finding("suspicious_value", param="search_term", ids=["evt_1"])
    naming = finding("unclear_naming", param="results_count")
    assert drop_repeats_of_exact([exact, repeat]) == [exact]
    assert drop_repeats_of_exact([exact, mixed])[1].event_ids == ["evt_2"]
    assert drop_repeats_of_exact([exact, other, naming]) == [exact, other, naming]
