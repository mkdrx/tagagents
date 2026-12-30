"""Wires the nodes together.

planner -> workers (parallel) -> impact -> report
"""

from collections.abc import Callable
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import RetryPolicy

from tagagents.graph.nodes import Nodes, planner, report
from tagagents.graph.state import AuditState
from tagagents.llm.base import RETRYABLE, LLMClient
from tagagents.schemas import AuditReport, Event, TrackingPlan
from tagagents.trace import Trace

# The default policy never retries ValueError, which includes Pydantic's validation errors.
# Naming our own exceptions makes malformed model output retryable, but not a bad API key.
DEFAULT_RETRY = RetryPolicy(
    max_attempts=3, initial_interval=2.0, backoff_factor=4.0, retry_on=RETRYABLE
)
MAX_CONCURRENCY = 8


def build_graph(
    llm: LLMClient,
    retry: RetryPolicy = DEFAULT_RETRY,
    trace: Trace | None = None,
) -> CompiledStateGraph:
    nodes = Nodes(llm, retry.max_attempts)
    graph = StateGraph(AuditState)

    def add(name: str, node: Callable, **options: Any) -> None:
        graph.add_node(name, trace.record(name, node) if trace else node, **options)

    add("planner", planner)
    # Without an error_handler, one worker that keeps failing would fail the whole run.
    add("worker", nodes.worker, retry_policy=retry, error_handler=nodes.worker_failed)
    add("impact", nodes.impact, retry_policy=retry, error_handler=nodes.impact_failed)
    add("report", report)

    # Nodes that choose their next step return a Command, so they have no edge here.
    graph.add_edge(START, "planner")
    graph.add_edge("worker", "impact")
    graph.add_edge("report", END)
    return graph.compile()


def run_audit(
    plan: TrackingPlan,
    events: list[Event],
    llm: LLMClient,
    retry: RetryPolicy = DEFAULT_RETRY,
    trace: Trace | None = None,
) -> AuditReport:
    """Pass an empty `trace` to record every step in it."""
    graph = build_graph(llm, retry, trace)
    state = graph.invoke({"plan": plan, "events": events}, {"max_concurrency": MAX_CONCURRENCY})
    if trace:
        trace.finish()
    return state["report"]
