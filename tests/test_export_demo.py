"""The demo may only show what was recorded."""

import json
import re

import pytest

from eval.run_eval import REPLAYED, ROOT, RUNS, Run
from scripts.export_demo import OUT, RAW_FILES, build

FILES = build()
DATASETS = [name for name in FILES if name != "index"]


def test_shipped_files_are_up_to_date():
    assert {p.stem for p in OUT.glob("*.json")} == FILES.keys()
    for name, content in FILES.items():
        assert json.loads((OUT / f"{name}.json").read_text("utf-8")) == content


def test_shipped_datasets_are_the_audited_files():
    raw = OUT / "raw"
    expected = {f"{name}/{file}" for name in DATASETS for file in RAW_FILES}
    assert {p.relative_to(raw).as_posix() for p in raw.rglob("*.json")} == expected
    for path in expected:
        assert (raw / path).read_bytes() == (ROOT / "data" / path).read_bytes()


@pytest.mark.parametrize("name", DATASETS)
def test_replay_matches_the_recorded_report(name):
    run = Run.model_validate_json((RUNS / f"{name}-workflow-1.json").read_text("utf-8"))
    data = FILES[name]
    shown = [i for i in data["run"]["issues"] if not i["dropped"]]
    assert sorted(i["evidence"] for i in shown) == sorted(f.evidence for f in run.report.findings)
    assert [i for s in data["run"]["steps"] for i in s["issues"]] == list(
        range(len(data["run"]["issues"]))
    )
    assert sum(s["calls"] for s in data["run"]["steps"]) == len(run.calls)
    assert not run.report.gaps


@pytest.mark.parametrize("name", DATASETS)
def test_every_event_the_site_links_to_is_included(name):
    data = FILES[name]
    wrong = [w for s in data["compare"]["systems"].values() for w in s["wrong"]]
    for entry in [*data["run"]["issues"], *data["compare"]["planted"]]:
        assert set(entry["eventIds"]) <= data["events"].keys()
    assert all(not w["inAnswerKey"] for w in wrong)


@pytest.mark.parametrize("split", ["final", "hard"])
def test_benchmark_matches_the_eval_report(split):
    report = (ROOT / "eval" / f"results_{split}.md").read_text("utf-8")
    [bench] = [b for b in FILES["index"]["benchmark"] if b["id"] == split]
    for system in ("single_llm", "code_plus_llm", REPLAYED, "workflow"):
        cells = re.search(rf"^\| {system} \| (.+) \|$", report, re.M)[1].split(" | ")
        mine = bench["systems"][system]
        assert cells[:3] == [str(mine["runs"]), f"{mine['precision']:.1%}", f"{mine['recall']:.1%}"]
        assert cells[-1] == f"{mine['trapsHit']}/{mine['traps']}"
