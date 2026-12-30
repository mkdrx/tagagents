"""Compare findings with the answer key."""

from collections.abc import Iterable

from pydantic import BaseModel

from eval.answer_key import AnswerKey, Decoy
from tagagents.schemas import Finding


class Counts(BaseModel):
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def __add__(self, other: "Counts") -> "Counts":
        return Counts(tp=self.tp + other.tp, fp=self.fp + other.fp, fn=self.fn + other.fn)

    @property
    def precision(self) -> float | None:
        reported = self.tp + self.fp
        return self.tp / reported if reported else None

    @property
    def recall(self) -> float | None:
        planted = self.tp + self.fn
        return self.tp / planted if planted else None


class Score(BaseModel):
    exact: Counts
    judgment: Counts
    decoys_hit: int
    decoys_total: int
    missed: list[str]
    false_alarms: list[str]


def score(findings: Iterable[Finding], key: AnswerKey) -> Score:
    """A finding is right when type, event and parameter match a planted issue.

    Duplicate reports of one issue count once. Event ids are not scored.
    """
    planted = {i.key for i in key.issues}
    found = {f.key: f for f in findings}

    def count(exact: bool) -> Counts:
        want = {k for k in planted if k[0].is_exact is exact}
        got = {k for k in found if k[0].is_exact is exact}
        return Counts(tp=len(got & want), fp=len(got - want), fn=len(want - got))

    wrong = [f for k, f in found.items() if k not in planted]
    wrong_targets = {(f.event_name, f.param_name) for f in wrong}
    wrong_pairs = {frozenset({f.event_name, f.related_event}) for f in wrong if f.related_event}

    def hit(decoy: Decoy) -> bool:
        if decoy.related_event:
            return frozenset({decoy.event_name, decoy.related_event}) in wrong_pairs
        return (decoy.event_name, decoy.param_name) in wrong_targets

    return Score(
        exact=count(True),
        judgment=count(False),
        decoys_hit=sum(hit(d) for d in key.decoys),
        decoys_total=len(key.decoys),
        missed=sorted(_label(*k) for k in planted - found.keys()),
        false_alarms=sorted(f"{_label(*f.key)}: {f.evidence}" for f in wrong),
    )


def _label(issue_type: str, events: frozenset[str], param: str | None) -> str:
    name = " / ".join(sorted(events)) + (f".{param}" if param else "")
    return f"{issue_type} {name}"
