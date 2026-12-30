"""Exact checks: plain code, no model. The plan gives one right answer."""

import json
from collections import defaultdict
from typing import Any

from tagagents.schemas import (
    Event,
    EventSpec,
    Finding,
    IssueType,
    ParamSpec,
    Severity,
    TrackingPlan,
)

T = IssueType

SEVERITY = {
    T.CONSENT_VIOLATION: Severity.CRITICAL,
    T.MISSING_PARAMETER: Severity.HIGH,
    T.WRONG_TYPE: Severity.HIGH,
    T.INVALID_VALUE: Severity.MEDIUM,
    T.UNDOCUMENTED_EVENT: Severity.MEDIUM,
    T.UNDOCUMENTED_PARAMETER: Severity.LOW,
}

_ABSENT = object()


def check_event(plan: TrackingPlan, event_name: str, events: list[Event]) -> list[Finding]:
    """Check every collected `event_name` event. One finding per issue, not per event."""
    events = [e for e in events if e.event_name == event_name]
    spec = plan.event(event_name)
    # (issue type, parameter) -> [(event, offending value)]
    hits: dict[tuple[IssueType, str | None], list[tuple[Event, Any]]] = defaultdict(list)

    for event in events:
        if spec is None:
            hits[T.UNDOCUMENTED_EVENT, None].append((event, _ABSENT))
            continue
        if not event.consent.allows(spec.required_consent):
            hits[T.CONSENT_VIOLATION, None].append((event, _ABSENT))
        for name, value in event.params.items():
            if spec.param(name) is None:
                hits[T.UNDOCUMENTED_PARAMETER, name].append((event, value))
        for param in spec.parameters:
            value = event.params.get(param.name, _ABSENT)
            for issue_type in _check_param(param, value, event):
                hits[issue_type, param.name].append((event, value))

    return [
        _finding(issue_type, event_name, spec, param_name, found, len(events))
        for (issue_type, param_name), found in hits.items()
    ]


def _check_param(param: ParamSpec, value: Any, event: Event) -> list[IssueType]:
    if value is _ABSENT:
        return [T.MISSING_PARAMETER] if param.required else []
    issues = []
    if not param.type.matches(value):
        issues.append(T.WRONG_TYPE)
    elif param.allowed_values is not None and value not in param.allowed_values:
        issues.append(T.INVALID_VALUE)
    if not event.consent.allows(param.required_consent):
        issues.append(T.CONSENT_VIOLATION)
    return issues


def _finding(
    issue_type: IssueType,
    event_name: str,
    spec: EventSpec | None,
    param_name: str | None,
    found: list[tuple[Event, Any]],
    total: int,
) -> Finding:
    param = spec.param(param_name) if spec and param_name else None
    needed = param.required_consent if param else (spec.required_consent if spec else [])
    consent = " and ".join(needed)
    sample = json.dumps(found[0][1]) if found[0][1] is not _ABSENT else ""
    type_name = param.type.value if param else ""
    allowed = ", ".join(param.allowed_values or []) if param else ""
    target = f"`{param_name}`" if param_name else f"`{event_name}`"

    problem, fix = {
        T.MISSING_PARAMETER: (
            f"Required parameter {target} is missing",
            f"Send {target} ({type_name}) with every `{event_name}` event.",
        ),
        T.WRONG_TYPE: (
            f"{target} should be {type_name} but {sample} was sent",
            f"Convert {target} to {type_name} before sending it.",
        ),
        T.INVALID_VALUE: (
            f"{target} is {sample}, which is not in the allowed list",
            f"Send one of: {allowed}.",
        ),
        T.CONSENT_VIOLATION: (
            f"{target} was sent without {consent}",
            f"Block {target} until {consent} is granted.",
        ),
        T.UNDOCUMENTED_PARAMETER: (
            f"{target} was sent (for example {sample}) but is not in the plan",
            f"Add {target} to the plan or stop sending it.",
        ),
        T.UNDOCUMENTED_EVENT: (
            f"{target} was collected but is not in the plan",
            f"Add {target} to the plan or remove the tag.",
        ),
    }[issue_type]

    return Finding(
        issue_type=issue_type,
        event_name=event_name,
        param_name=param_name,
        severity=SEVERITY[issue_type],
        evidence=f"{problem} in {len(found)} of {total} `{event_name}` events.",
        event_ids=[e.event_id for e, _ in found],
        suggested_fix=fix,
    )
