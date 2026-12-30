"""Records what each step of a run did, so a finished run can be replayed later.

Recording wraps the nodes from the outside: it never changes a prompt or a decision.
"""

import threading
import time
from collections.abc import Callable
from contextvars import ContextVar
from functools import wraps
from typing import Any

from langgraph.types import Command, Send
from pydantic import BaseModel, PrivateAttr

from tagagents.graph.state import Candidate, Task
from tagagents.schemas import Finding


class Step(BaseModel):
    """One attempt at running a node. A retry is a new step."""

    number: int  # LLMCall.step refers to this
    node: str
    task: Task | None = None  # workers only
    attempt: int = 1
    started: float  # seconds since the run started
    ended: float | None = None
    throttled: float = 0.0  # part of the time spent waiting for the request quota
    error: str | None = None
    # What the step produced:
    tasks: list[Task] = []  # work handed out by the planner
    candidates: list[Candidate] = []
    ungrounded: list[Finding] = []  # model claims about things that do not exist, dropped by code
    impacts: dict[str, str] = {}  # candidate id -> business impact


# Each parallel worker runs in its own context, so this is always the caller's own step.
_current: ContextVar[Step | None] = ContextVar("current_step", default=None)


def current_step_number() -> int | None:
    step = _current.get()
    return step.number if step else None


def add_throttled(seconds: float) -> None:
    if step := _current.get():
        step.throttled += seconds


def add_ungrounded(finding: Finding) -> None:
    if step := _current.get():
        step.ungrounded.append(finding)


class Trace(BaseModel):
    steps: list[Step] = []
    # Candidate id -> ids of the repeats that were merged into it.
    merged: dict[str, list[str]] = {}

    _started: float = PrivateAttr(default_factory=time.perf_counter)
    _lock: Any = PrivateAttr(default_factory=threading.Lock)

    def record(self, name: str, node: Callable) -> Callable:
        """`wraps` keeps the type hints, which LangGraph reads to route and to pick the input."""

        @wraps(node)
        def recorded(data: Any) -> Any:
            step = self._begin(name, data.get("task"))
            token = _current.set(step)
            try:
                result = node(data)
                _save_output(step, result)
                return result
            except Exception as exc:
                step.error = f"{type(exc).__name__}: {exc}"
                raise
            finally:
                step.ended = self._now()
                _current.reset(token)

        return recorded

    def finish(self) -> None:
        """Work out which candidates were repeats of the same issue."""
        first: dict = {}
        for step in self.steps:
            for c in step.candidates:
                kept = first.setdefault(c.finding.key, c.id)
                if kept != c.id:
                    self.merged.setdefault(kept, []).append(c.id)

    def _now(self) -> float:
        return time.perf_counter() - self._started

    def _begin(self, name: str, task: Task | None) -> Step:
        with self._lock:
            attempt = 1
            for earlier in reversed(self.steps):
                if earlier.node == name and earlier.task == task:
                    attempt = earlier.attempt + 1 if earlier.error else 1
                    break
            step = Step(
                number=len(self.steps), node=name, task=task, attempt=attempt, started=self._now()
            )
            self.steps.append(step)
            return step


def _save_output(step: Step, result: dict | Command) -> None:
    if isinstance(result, Command):
        update = result.update or {}
        sends = result.goto if isinstance(result.goto, list) else []
        step.tasks = [s.arg["task"] for s in sends if isinstance(s, Send)]
    else:
        update = result
    step.candidates = list(update.get("candidates", []))
    step.impacts = dict(update.get("impacts", {}))
