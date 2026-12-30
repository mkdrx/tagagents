"""The steps of the workflow. Each node reads the state and returns an update to it."""

from collections.abc import Iterable
from itertools import batched
from typing import Literal

from langgraph.errors import NodeError
from langgraph.types import Command, Send
from pydantic import BaseModel, Field

from tagagents.checks import judgment
from tagagents.checks.exact import check_event
from tagagents.graph.state import AuditState, Candidate, Task, TaskKind, WorkerInput
from tagagents.llm.base import RETRYABLE, LLMClient
from tagagents.schemas import (
    AuditReport,
    Event,
    Finding,
    Gap,
    IssueType,
    Severity,
    TrackingPlan,
)
from tagagents.trace import add_ungrounded

NAMING_BATCH = 10  # plan events per naming task
VALUES_BATCH = 5  # event names per values task; each brings its collected events

ISSUE_FOR_KIND = {
    TaskKind.NAMING: IssueType.UNCLEAR_NAMING,
    TaskKind.DUPLICATES: IssueType.LIKELY_DUPLICATE,
    TaskKind.VALUES: IssueType.SUSPICIOUS_VALUE,
}
SEVERITY_ORDER = list(Severity)


class Impact(BaseModel):
    number: int
    business_impact: str = Field(description="One sentence: which report or decision suffers.")


class ImpactOutput(BaseModel):
    impacts: list[Impact] = Field(default_factory=list)


# --- Planner ----------------------------------------------------------------


def plan_tasks(plan: TrackingPlan, events: list[Event]) -> list[Task]:
    """Plain code, so that no event can be skipped."""
    planned = [e.name for e in plan.events]
    collected = list(dict.fromkeys(e.event_name for e in events))
    everything = list(dict.fromkeys([*planned, *collected]))
    with_values = [n for n in planned if n in collected]

    tasks = [
        Task(id=f"exact:{name}", kind=TaskKind.EXACT, event_names=[name]) for name in everything
    ]
    tasks += _batches(TaskKind.NAMING, planned, NAMING_BATCH)
    tasks += _batches(TaskKind.VALUES, with_values, VALUES_BATCH)
    # Duplicates can be anywhere in the plan, so this task needs all of it.
    tasks.append(Task(id="duplicates", kind=TaskKind.DUPLICATES, event_names=planned))
    return tasks


def _batches(kind: TaskKind, names: list[str], size: int) -> list[Task]:
    return [
        Task(id=f"{kind.value}:{n}", kind=kind, event_names=list(batch))
        for n, batch in enumerate(batched(names, size), start=1)
    ]


def send(task: Task, state: AuditState) -> Send:
    events = [e for e in state["events"] if e.event_name in task.event_names]
    return Send("worker", WorkerInput(task=task, plan=state["plan"], events=events))


def planner(state: AuditState) -> Command[Literal["worker"]]:
    tasks = plan_tasks(state["plan"], state["events"])
    return Command(goto=[send(task, state) for task in tasks])


# --- Shared helpers ---------------------------------------------------------


def final_candidates(state: AuditState) -> list[Candidate]:
    """One candidate per distinct issue, without the ones that repeat an exact finding."""
    first_id: dict = {}
    for c in state.get("candidates", []):
        first_id.setdefault(c.finding.key, c.id)
    merged = judgment.merge_same_issue(c.finding for c in state.get("candidates", []))
    return [
        Candidate(id=first_id[f.key], finding=f) for f in judgment.drop_repeats_of_exact(merged)
    ]


def _gap(task_id: str, event_names: list[str], error: BaseException, max_attempts: int) -> Gap:
    attempts = max_attempts if isinstance(error, RETRYABLE) else 1
    message = f"{type(error).__name__}: {error}"
    return Gap(task_id=task_id, event_names=event_names, attempts=attempts, error=message)


class Nodes:
    """Nodes that need the model or the retry settings."""

    def __init__(self, llm: LLMClient, max_attempts: int) -> None:
        self.llm = llm
        self.max_attempts = max_attempts

    # --- Worker ---

    def worker(self, data: WorkerInput) -> dict:
        task, plan, events = data["task"], data["plan"], data["events"]
        if task.kind is TaskKind.EXACT:
            findings: Iterable[Finding] = check_event(plan, task.event_names[0], events)
        else:
            findings = self._judgment_findings(task, plan, events)
        return {
            "candidates": [
                Candidate(id=f"{task.id}#{n}", finding=f) for n, f in enumerate(findings, start=1)
            ]
        }

    def _judgment_findings(
        self, task: Task, plan: TrackingPlan, events: list[Event]
    ) -> list[Finding]:
        issue_type = ISSUE_FOR_KIND[task.kind]
        if task.kind is TaskKind.VALUES:
            prompt = judgment.values_prompt(plan, task.event_names, events)
        else:
            prompt = judgment.judgment_prompt(issue_type, plan, task.event_names)
        answer = self.llm.generate(judgment.SYSTEM, prompt, judgment.ModelFindings)
        findings = []
        for claim in (f.to_finding() for f in answer.findings):
            if grounded := judgment.ground(claim, {issue_type}, plan, events):
                findings.append(grounded)
            else:
                add_ungrounded(claim)
        return findings

    def worker_failed(self, data: WorkerInput, error: NodeError) -> Command[Literal["impact"]]:
        """Runs when the retries are used up. Records the gap so the audit can continue."""
        task = data["task"]
        gap = _gap(task.id, task.event_names, error.error, self.max_attempts)
        return Command(update={"gaps": [gap]}, goto="impact")

    # --- Impact ---

    def impact(self, state: AuditState) -> Command[Literal["report"]]:
        """Explain in one call why each issue matters to the business."""
        kept = final_candidates(state)
        if not kept:
            return Command(goto="report")
        listing = "\n".join(
            f"{n}. {judgment.describe(c.finding)}" for n, c in enumerate(kept, start=1)
        )
        prompt = (
            "For each numbered tracking issue, say what it does to the business: which report, "
            "campaign or decision becomes wrong or risky.\n"
            "consent_violation is different: data was collected or shared although the user "
            "refused permission. Its impact is the privacy and legal risk of holding or sharing "
            "that data. "
            "Do not describe it as missing, undercounted or skewed data.\n\n"
            f"ISSUES\n{listing}"
        )
        answer = self.llm.generate(judgment.SYSTEM, prompt, ImpactOutput)
        impacts = {
            kept[i.number - 1].id: i.business_impact
            for i in answer.impacts
            if 1 <= i.number <= len(kept)
        }
        return Command(update={"impacts": impacts}, goto="report")

    def impact_failed(self, state: AuditState, error: NodeError) -> Command[Literal["report"]]:
        return Command(
            update={"gaps": [_gap("impact", [], error.error, self.max_attempts)]}, goto="report"
        )


# --- Report -----------------------------------------------------------------


def report(state: AuditState) -> dict:
    impacts = state.get("impacts", {})
    findings = [
        c.finding.model_copy(update={"business_impact": impacts.get(c.id)})
        for c in final_candidates(state)
    ]
    findings.sort(key=lambda f: (-SEVERITY_ORDER.index(f.severity), f.event_name))
    return {
        "report": AuditReport(
            plan_name=state["plan"].name,
            events_audited=len(state["events"]),
            findings=findings,
            gaps=state.get("gaps", []),
        )
    }
