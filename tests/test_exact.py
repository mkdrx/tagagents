from scripts.generate_data import DATASETS, build_dataset
from tagagents.checks.exact import check_event
from tagagents.graph.nodes import plan_tasks
from tests.oracle import exact_issues


def test_exact_checks_agree_with_the_oracle():
    """Two independent implementations, same answer on every shipped dataset."""
    for name, (seed, split) in DATASETS.items():
        plan, events, _ = build_dataset(name, seed, split)
        names = {n for t in plan_tasks(plan, events) for n in t.event_names}
        found = {
            (f.issue_type.value, f.event_name, f.param_name): set(f.event_ids)
            for event_name in names
            for f in check_event(plan, event_name, events)
        }
        assert found == exact_issues(
            plan.model_dump(mode="json"), [e.model_dump(mode="json") for e in events]
        )


def test_evidence_is_readable():
    plan, events, key = build_dataset("dev", 7, "dev")
    issue = next(i for i in key.issues if i.issue_type == "wrong_type")
    findings = check_event(plan, issue.event_name, events)
    finding = next(f for f in findings if f.key == issue.key)
    assert issue.param_name in finding.evidence
    assert f"{len(issue.event_ids)} of " in finding.evidence
