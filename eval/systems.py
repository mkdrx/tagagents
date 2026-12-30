"""The four systems under comparison. All take the same input and use the same model."""

import time
from collections.abc import Callable

from langgraph.types import RetryPolicy
from pydantic import BaseModel

from tagagents.checks import judgment
from tagagents.checks.exact import check_event
from tagagents.graph.build import DEFAULT_RETRY, run_audit
from tagagents.llm.base import RETRYABLE, LLMClient, LLMError
from tagagents.schemas import AuditReport, Event, Finding, Gap, TrackingPlan

EXACT_DEFINITIONS = """\
missing_parameter: a required parameter is absent from an event. Set param_name.
wrong_type: a value has a different JSON type than planned. An integer is a valid number. \
Set param_name.
invalid_value: a value of the right type is not in allowed_values (case-sensitive). \
Set param_name.
consent_violation: an event or parameter was sent although a consent type listed in its \
required_consent was denied. Set param_name only when the rule belongs to the parameter.
undocumented_parameter: a planned event carries a parameter that is not in the plan. \
Set param_name.
undocumented_event: an event was collected that is not in the plan."""

JUDGMENT_DEFINITIONS = "\n".join(judgment.DEFINITIONS.values())


def ask(
    llm: LLMClient, prompt: str, schema: type[BaseModel], retry: RetryPolicy = DEFAULT_RETRY
) -> BaseModel:
    """One model call with the same retry schedule as the workflow."""
    wait = retry.initial_interval
    for attempt in range(1, retry.max_attempts + 1):
        try:
            return llm.generate(judgment.SYSTEM, prompt, schema)
        except RETRYABLE:
            if attempt == retry.max_attempts:
                raise
            time.sleep(wait)
            wait *= retry.backoff_factor
    raise AssertionError("unreachable")


def _exact(plan: TrackingPlan, events: list[Event]) -> list[Finding]:
    names = dict.fromkeys([*(e.name for e in plan.events), *(e.event_name for e in events)])
    return [f for name in names for f in check_event(plan, name, events)]


def _report(
    plan: TrackingPlan,
    events: list[Event],
    findings: list[Finding],
    error: LLMError | None = None,
) -> AuditReport:
    gaps = []
    if error:
        attempts = DEFAULT_RETRY.max_attempts if isinstance(error, RETRYABLE) else 1
        gaps = [Gap(task_id="single_call", event_names=[], attempts=attempts, error=str(error))]
    return AuditReport(
        plan_name=plan.name, events_audited=len(events), findings=findings, gaps=gaps
    )


def code_only(plan: TrackingPlan, events: list[Event], llm: LLMClient) -> AuditReport:
    return _report(plan, events, _exact(plan, events))


def single_llm(plan: TrackingPlan, events: list[Event], llm: LLMClient) -> AuditReport:
    """One call does everything, from the complete raw data (consent included)."""
    lines = "\n".join(e.model_dump_json(exclude={"timestamp", "user_pseudo_id"}) for e in events)
    prompt = (
        "Audit these events against the plan. Find every issue of the types below. Report each "
        "combination of issue type, event name and parameter once, with all affected events in "
        f"event_ids.\n\nISSUE TYPES\n{EXACT_DEFINITIONS}\n{JUDGMENT_DEFINITIONS}\n\n"
        f"TRACKING PLAN (JSON)\n{plan.model_dump_json(exclude_none=True)}\n\n"
        f"COLLECTED EVENTS (one JSON per line)\n{lines}"
    )
    try:
        answer = ask(llm, prompt, judgment.ModelFindings)
    except LLMError as error:
        return _report(plan, events, [], error)
    return _report(plan, events, [f.to_finding() for f in answer.findings])


def code_plus_llm(plan: TrackingPlan, events: list[Event], llm: LLMClient) -> AuditReport:
    """Code for exact checks and one call for all judgment checks. No parallelism."""
    exact = _exact(plan, events)
    prompt = (
        f"Find every issue of the types below. {judgment.SKIP_EXACT}\n\n{JUDGMENT_DEFINITIONS}\n\n"
        f"TRACKING PLAN\n{judgment.render_plan(plan)}\n\n"
        f"COLLECTED EVENTS\n{judgment.render_events(events)}"
    )
    try:
        answer = ask(llm, prompt, judgment.ModelFindings)
    except LLMError as error:
        return _report(plan, events, exact, error)
    allowed = set(judgment.DEFINITIONS)
    grounded = (judgment.ground(f.to_finding(), allowed, plan, events) for f in answer.findings)
    found = judgment.merge_same_issue(f for f in grounded if f)
    return _report(plan, events, judgment.drop_repeats_of_exact(exact + found))


SYSTEMS: dict[str, Callable[[TrackingPlan, list[Event], LLMClient], AuditReport]] = {
    "code_only": code_only,
    "single_llm": single_llm,
    "code_plus_llm": code_plus_llm,
    "workflow": run_audit,
}
