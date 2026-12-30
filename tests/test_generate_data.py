import json
from collections import Counter
from pathlib import Path

import pytest

from scripts import shop
from scripts.generate_data import (
    DATA_DIR,
    DATASETS,
    KEYS_DIR,
    Dataset,
    build_dataset,
    write_dataset,
)
from tagagents.schemas import IssueType, TrackingPlan
from tests.oracle import exact_issues

SPLITS = ("dev", "test", "tune", "hard")
# The shipped datasets plus extra seeds, to catch generator bugs that need an unlucky draw.
CASES = [(name, seed, split) for name, (seed, split) in DATASETS.items()]
CASES += [(f"extra_{split}_{s}", s, split) for split in SPLITS for s in range(100)]


@pytest.fixture(scope="module", params=CASES, ids=lambda case: case[0])
def dataset(request) -> Dataset:
    return build_dataset(*request.param)


def as_json(dataset: Dataset) -> tuple[dict, list[dict]]:
    return dataset.plan.model_dump(mode="json"), [e.model_dump(mode="json") for e in dataset.events]


def test_exact_issues_match_the_key(dataset):
    """Nothing planted is missing from the key, and nothing else is broken by accident."""
    expected = {
        (i.issue_type.value, i.event_name, i.param_name): set(i.event_ids)
        for i in dataset.key.issues
        if i.issue_type.is_exact
    }
    assert exact_issues(*as_json(dataset)) == expected


def test_issue_mix(dataset):
    hard = dataset.key.split in shop.TWIN_VALUES
    assert Counter(i.issue_type for i in dataset.key.issues) == {
        IssueType.MISSING_PARAMETER: 3,
        IssueType.WRONG_TYPE: 3,
        IssueType.INVALID_VALUE: 2,
        IssueType.CONSENT_VIOLATION: 2,
        IssueType.UNDOCUMENTED_PARAMETER: 1,
        IssueType.UNDOCUMENTED_EVENT: 1,
        IssueType.LIKELY_DUPLICATE: 2,
        IssueType.UNCLEAR_NAMING: 3,
        IssueType.SUSPICIOUS_VALUE: 5 if hard else 3,
    }
    assert len({i.key for i in dataset.key.issues}) == (22 if hard else 20)
    assert len(dataset.key.decoys) == 12 if hard else len(dataset.key.decoys) >= 2


def test_judgment_issues_are_really_in_the_data(dataset):
    events = {e.event_id: e for e in dataset.events}
    for issue in dataset.key.issues:
        if issue.issue_type.is_exact:
            continue
        spec = dataset.plan.event(issue.event_name)
        assert spec is not None
        if issue.param_name:
            assert spec.param(issue.param_name)
        if issue.issue_type is IssueType.LIKELY_DUPLICATE:
            assert dataset.plan.event(issue.related_event)
        if issue.issue_type is IssueType.SUSPICIOUS_VALUE:
            split = dataset.key.split
            if split in shop.TWIN_VALUES:
                bad = {t.real[t.param] for t in shop.TWIN_VALUES[split]}
            else:
                bad = {b.value for b in shop.BAD_VALUES[split]}
            assert issue.event_ids
            assert all(events[i].params[issue.param_name] in bad for i in issue.event_ids)


def test_issues_and_decoys_never_share_an_event(dataset):
    entries = [*dataset.key.issues, *dataset.key.decoys]
    ids = [event_id for entry in entries for event_id in entry.event_ids]
    assert len(ids) == len(set(ids))


def test_related_values_agree(dataset):
    """Otherwise a good auditor would report mismatches that are not in the key."""
    planted = {i for entry in [*dataset.key.issues, *dataset.key.decoys] for i in entry.event_ids}
    pages = {(p["path"], p["title"]) for p in shop.PAGES}
    products = {(p["id"], p["name"], p["price"]) for p in shop.PRODUCTS}
    for event in dataset.events:
        if event.event_id in planted:
            continue
        p = event.params
        if event.event_name == "page_view":
            assert (p["page_path"], p["page_title"]) in pages
        if "item_name" in p:
            assert (p["item_id"], p["item_name"], p["price"]) in products


def test_traps_are_in_the_data_and_never_share_a_target_with_an_issue(dataset):
    if dataset.key.split not in shop.TWIN_VALUES:
        pytest.skip("only the hard datasets are built from twins")
    events = {e.event_id: e for e in dataset.events}
    twins = {(t.event, t.param): t for t in shop.TWIN_VALUES[dataset.key.split]}
    issue_keys = {i.key for i in dataset.key.issues}
    for decoy in dataset.key.decoys:
        if decoy.related_event:
            assert dataset.plan.event(decoy.event_name) and dataset.plan.event(decoy.related_event)
            names = frozenset({decoy.event_name, decoy.related_event})
            assert (IssueType.LIKELY_DUPLICATE, names, None) not in issue_keys
            continue
        twin = twins[decoy.event_name, decoy.param_name]
        assert dataset.plan.event(twin.event).param(twin.param).description == twin.description
        [event_id] = decoy.event_ids
        assert twin.trap.items() <= events[event_id].params.items()
        assert (IssueType.SUSPICIOUS_VALUE, frozenset({twin.event}), twin.param) not in issue_keys


def test_tune_and_hard_share_no_examples():
    def values(split):
        return {
            (t.event, t.param, str(v)) for t in shop.TWIN_VALUES[split] for v in (t.trap, t.real)
        }

    def names(split):
        return {n for p in shop.TWIN_PAIRS[split] for n in (p.trap_name, p.real_name)}

    assert values("tune").isdisjoint(values("hard"))
    assert names("tune").isdisjoint(names("hard"))
    assert {r.new_name for r in shop.RENAMES["tune"]}.isdisjoint(
        r.new_name for r in shop.RENAMES["hard"]
    )


def test_same_seed_gives_the_same_files(tmp_path):
    for run in ("a", "b"):
        write_dataset(build_dataset("dev", 7, "dev"), tmp_path / run, tmp_path / run / "keys")
    files = [p.relative_to(tmp_path / "a") for p in (tmp_path / "a").rglob("*.json")]
    assert len(files) == 3
    for file in files:
        assert (tmp_path / "a" / file).read_bytes() == (tmp_path / "b" / file).read_bytes()


@pytest.mark.parametrize("name", DATASETS)
def test_shipped_files_are_up_to_date(name, tmp_path):
    write_dataset(build_dataset(name, *DATASETS[name]), tmp_path, tmp_path / "keys")
    for file in ("plan.json", "events.json"):
        assert (DATA_DIR / name / file).read_text("utf-8") == (tmp_path / name / file).read_text(
            "utf-8"
        )
    assert (KEYS_DIR / f"{name}.json").read_text("utf-8") == (
        tmp_path / "keys" / f"{name}.json"
    ).read_text("utf-8")


def test_dev_and_test_share_no_judgment_examples():
    assert {d.name for d in shop.DUPLICATES["dev"]}.isdisjoint(
        d.name for d in shop.DUPLICATES["test"]
    )
    assert {r.new_name for r in shop.RENAMES["dev"]}.isdisjoint(
        r.new_name for r in shop.RENAMES["test"]
    )
    assert {(b.event, b.param, b.value) for b in shop.BAD_VALUES["dev"]}.isdisjoint(
        (b.event, b.param, b.value) for b in shop.BAD_VALUES["test"]
    )


# --- The answer key must stay out of the workflow's reach ---


def test_data_folder_reveals_nothing_about_the_key():
    assert {p.name for p in DATA_DIR.rglob("*") if p.is_file()} == {"plan.json", "events.json"}
    for path in DATA_DIR.rglob("*.json"):
        content = path.read_text("utf-8").lower()
        for word in ("planted", "decoy", "answer", "issue_type", "judgment"):
            assert word not in content, f"{word!r} found in {path}"


def test_input_files_contain_only_schema_fields():
    for name in DATASETS:
        TrackingPlan.model_validate_json((DATA_DIR / name / "plan.json").read_text("utf-8"))
        for event in json.loads((DATA_DIR / name / "events.json").read_text("utf-8")):
            assert event.keys() == {
                "event_id",
                "event_name",
                "timestamp",
                "user_pseudo_id",
                "consent",
                "params",
            }


def test_package_never_mentions_the_answer_key():
    source = Path(__file__).resolve().parent.parent / "src" / "tagagents"
    for path in source.rglob("*.py"):
        code = path.read_text("utf-8")
        for forbidden in ("answer_key", "import eval", "from eval", "from scripts"):
            assert forbidden not in code, f"{forbidden!r} found in {path}"
