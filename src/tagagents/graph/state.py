"""What flows through the graph.

The state is a TypedDict holding Pydantic objects: LangGraph only validates Pydantic state at
the first node, so a Pydantic state would cost time without protecting the later nodes.
"""

import operator
from enum import StrEnum
from typing import Annotated, TypedDict

from pydantic import BaseModel

from tagagents.schemas import AuditReport, Event, Finding, Gap, TrackingPlan


class TaskKind(StrEnum):
    EXACT = "exact"
    NAMING = "naming"
    DUPLICATES = "duplicates"
    VALUES = "values"


class Candidate(BaseModel):
    """A finding with an id, so that the recording can refer to it."""

    id: str
    finding: Finding


class Task(BaseModel):
    id: str
    kind: TaskKind
    event_names: list[str]


class AuditState(TypedDict, total=False):
    plan: TrackingPlan
    events: list[Event]
    # Parallel workers write to these keys at the same time. The reducer (operator.add) tells
    # LangGraph to append the updates; without one, simultaneous writes are an error.
    candidates: Annotated[list[Candidate], operator.add]
    gaps: Annotated[list[Gap], operator.add]
    impacts: dict[str, str]
    report: AuditReport


class WorkerInput(TypedDict):
    """Send gives each worker its own input: one task and only the events it needs."""

    task: Task
    plan: TrackingPlan
    events: list[Event]
