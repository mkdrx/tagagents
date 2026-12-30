"""A deliberately simple second implementation of the exact checks.

It verifies the generator without relying on the auditor's own code, so the same bug
cannot hide in both.
"""

from collections import defaultdict

PYTHON_TYPES = {"string": (str,), "integer": (int,), "number": (int, float), "boolean": (bool,)}


def exact_issues(plan: dict, events: list[dict]) -> dict[tuple, set[str]]:
    """Map (issue type, event, parameter) to the ids of the events that show it."""
    specs = {e["name"]: e for e in plan["events"]}
    found = defaultdict(set)

    def denied(event, required):
        return any(event["consent"][c] != "granted" for c in required)

    for event in events:
        name, params, event_id = event["event_name"], event["params"], event["event_id"]
        if name not in specs:
            found["undocumented_event", name, None].add(event_id)
            continue
        if denied(event, specs[name]["required_consent"]):
            found["consent_violation", name, None].add(event_id)
        documented = {p["name"]: p for p in specs[name]["parameters"]}
        for extra in params.keys() - documented.keys():
            found["undocumented_parameter", name, extra].add(event_id)
        for param, spec in documented.items():
            if param not in params:
                if spec["required"]:
                    found["missing_parameter", name, param].add(event_id)
                continue
            value = params[param]
            if type(value) not in PYTHON_TYPES[spec["type"]]:
                found["wrong_type", name, param].add(event_id)
            elif spec["allowed_values"] and value not in spec["allowed_values"]:
                found["invalid_value", name, param].add(event_id)
            if denied(event, spec["required_consent"]):
                found["consent_violation", name, param].add(event_id)
    return dict(found)
