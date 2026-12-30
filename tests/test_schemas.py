import pytest
from pydantic import ValidationError

from tagagents.schemas import (
    ConsentState,
    ConsentType,
    Event,
    EventSpec,
    Finding,
    IssueType,
    ParamSpec,
    ParamType,
    Severity,
    TrackingPlan,
)


@pytest.mark.parametrize(
    ("param_type", "value", "expected"),
    [
        (ParamType.STRING, "a", True),
        (ParamType.STRING, 1, False),
        (ParamType.INTEGER, 1, True),
        (ParamType.INTEGER, 1.5, False),
        (ParamType.INTEGER, "1", False),
        (ParamType.INTEGER, True, False),
        (ParamType.NUMBER, 1, True),
        (ParamType.NUMBER, 1.5, True),
        (ParamType.NUMBER, True, False),
        (ParamType.BOOLEAN, True, True),
        (ParamType.BOOLEAN, "true", False),
        (ParamType.STRING, None, False),
    ],
)
def test_param_type_matches(param_type, value, expected):
    assert param_type.matches(value) is expected


def test_event_params_are_not_coerced():
    """Coercion would hide the wrong-type errors we are looking for."""
    raw = {"text": "1", "whole": 1, "real": 1.0, "flag": True, "none": None, "list": [1]}
    event = Event(
        event_id="e1",
        event_name="x",
        timestamp="2026-11-02T08:00:00Z",
        user_pseudo_id="1",
        consent={"analytics_storage": "granted", "ad_storage": "denied"},
        params=raw,
    )
    loaded = Event.model_validate_json(event.model_dump_json()).params
    assert loaded == raw
    assert {k: type(v) for k, v in loaded.items()} == {k: type(v) for k, v in raw.items()}


def test_plan_rejects_bad_definitions():
    param = ParamSpec(name="a", type="string", description="")
    event = EventSpec(name="e", description="", parameters=[])
    with pytest.raises(ValidationError, match="duplicate parameter"):
        EventSpec(name="e", description="", parameters=[param, param])
    with pytest.raises(ValidationError, match="duplicate event"):
        TrackingPlan(name="p", events=[event, event])
    with pytest.raises(ValidationError, match="only supported for strings"):
        ParamSpec(name="a", type="integer", description="", allowed_values=["1"])
    with pytest.raises(ValidationError, match="Extra inputs"):
        ParamSpec(name="a", type="string", description="", requird=True)


def test_consent_allows():
    state = ConsentState(analytics_storage="granted", ad_storage="denied")
    assert state.allows([])
    assert state.allows([ConsentType.ANALYTICS])
    assert not state.allows([ConsentType.ANALYTICS, ConsentType.ADS])


def test_duplicate_findings_match_in_either_direction():
    def duplicate(event, related):
        return Finding(
            issue_type=IssueType.LIKELY_DUPLICATE,
            event_name=event,
            related_event=related,
            severity=Severity.MEDIUM,
            evidence="",
            suggested_fix="",
        )

    assert duplicate("a", "b").key == duplicate("b", "a").key
    assert duplicate("a", "b").key != duplicate("a", "c").key
