"""Generate synthetic datasets with known errors.

    uv run python -m scripts.generate_data

Writes `data/<dataset>/plan.json` and `events.json` (what the auditor sees) and
`eval/answer_keys/<dataset>.json` (what only the evaluation sees).
"""

from datetime import datetime, timedelta
from pathlib import Path
from random import Random
from typing import Any, Literal, NamedTuple

from pydantic import BaseModel

from eval.answer_key import AnswerKey, Decoy, PlantedIssue
from scripts import shop
from tagagents.schemas import (
    ConsentType,
    Event,
    EventSpec,
    IssueType,
    ParamSpec,
    ParamType,
    TrackingPlan,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
KEYS_DIR = ROOT / "eval" / "answer_keys"

Split = Literal["dev", "test", "tune", "hard"]
DATASETS: dict[str, tuple[int, Split]] = {
    "dev": (7, "dev"),
    # The judge was improved after looking at the results on test_*, so those are no longer
    # unseen. The final score comes from final_*.
    **{f"test_{seed}": (seed, "test") for seed in range(101, 106)},
    **{f"final_{seed}": (seed, "test") for seed in range(201, 206)},
    # Harder: many traps, each with a real issue that looks like it. tune_* is for checking
    # that the traps work. hard_* stays unseen until everything is frozen.
    **{f"tune_{seed}": (seed, "tune") for seed in range(301, 303)},
    **{f"hard_{seed}": (seed, "hard") for seed in range(401, 405)},
}

# 20 planted issues per dataset: 12 exact, 8 judgment.
N_MISSING, N_WRONG_TYPE, N_INVALID, N_DUPLICATES, N_RENAMES, N_BAD_VALUES = 3, 3, 2, 2, 3, 3
# Hard datasets: 22 issues (12 exact, 10 judgment) and 12 traps.
N_TRAP_VALUES, N_REAL_VALUES, N_TRAP_PAIRS, N_REAL_PAIRS = 9, 5, 3, 2
MAX_EXACT_PER_EVENT = 2
START = datetime(2026, 11, 2, 8, 0)


class Dataset(NamedTuple):
    plan: TrackingPlan
    events: list[Event]
    key: AnswerKey


class _Builder:
    def __init__(self, name: str, seed: int, split: Split) -> None:
        self.name, self.seed, self.split = name, seed, split
        self.rng = Random(seed)
        self.templates = {t.spec.name: t for t in shop.clean_events()}
        self.rows: list[dict[str, Any]] = []
        self.used_rows: set[int] = set()  # rows already carrying an issue or a decoy
        self.used_params: set[tuple[str, str]] = set()  # at most one issue per parameter
        self.exact_per_event: dict[str, int] = {}
        # Issues point at row numbers until the final event ids exist.
        self.issues: list[tuple[PlantedIssue, list[int]]] = []
        self.decoys: list[tuple[Decoy, list[int]]] = []

    def build(self) -> Dataset:
        hard = self.split in shop.TWIN_VALUES
        # Plan issues come first, so that events match the final names.
        if hard:
            self._describe_twin_values()
            self._plant_twin_pairs()
        else:
            self._plant_duplicates()
        self._plant_renames()
        self._emit_valid_events()
        # Judgment issues and decoys have fixed targets; exact ones can go anywhere.
        if hard:
            self._plant_twin_values()
        else:
            self._plant_bad_values()
            self._plant_decoys()
        self._plant_consent()
        self._plant_exact_params()
        self._plant_undocumented()
        return self._finish()

    # --- helpers ---

    def _specs(self) -> list[EventSpec]:
        return [t.spec for t in self.templates.values()]

    def _record(self, issue_type: IssueType, event: str, rows: list[int], **kw: Any) -> None:
        issue = PlantedIssue(issue_type=issue_type, event_name=event, **kw)
        self.issues.append((issue, rows))
        if issue.param_name:
            self.used_params.add((event, issue.param_name))
        if issue.issue_type.is_exact:
            self.exact_per_event[event] = self.exact_per_event.get(event, 0) + 1

    def _take_rows(self, event: str, count: int | None = None) -> list[int]:
        """Reserve unused rows of an event, so issues never overlap on the same row."""
        free = [
            i
            for i, row in enumerate(self.rows)
            if row["event_name"] == event and i not in self.used_rows
        ]
        picked = self.rng.sample(free, count or self.rng.randint(1, 2))
        self.used_rows.update(picked)
        return picked

    def _exists(self, event: str, param: str | None) -> bool:
        """False when a rename removed the target."""
        template = self.templates.get(event)
        return template is not None and (param is None or param in template.makers)

    # --- plan issues ---

    def _plant_duplicates(self) -> None:
        for dup in self.rng.sample(shop.DUPLICATES[self.split], N_DUPLICATES):
            self._plant_duplicate(dup.original, dup.name, dup.description)

    def _plant_duplicate(self, original: str, name: str, description: str) -> None:
        self._copy_event(original, name, description)
        self._record(
            IssueType.LIKELY_DUPLICATE,
            original,
            [],
            related_event=name,
            note=f"{name} tracks the same action as {original}.",
        )

    def _copy_event(self, original: str, name: str, description: str) -> None:
        source = self.templates[original]
        spec = source.spec.model_copy(update={"name": name, "description": description}, deep=True)
        self.templates[name] = shop.EventTemplate(spec, dict(source.makers))

    def _describe_twin_values(self) -> None:
        """Every rule goes in the plan, so an unusual description gives nothing away."""
        for twin in shop.TWIN_VALUES[self.split]:
            self.templates[twin.event].spec.param(twin.param).description = twin.description

    def _plant_twin_pairs(self) -> None:
        pairs = self.rng.sample(shop.TWIN_PAIRS[self.split], N_TRAP_PAIRS + N_REAL_PAIRS)
        for n, pair in enumerate(pairs):
            if n >= N_TRAP_PAIRS:
                self._plant_duplicate(pair.original, pair.real_name, pair.real_description)
                continue
            self._copy_event(pair.original, pair.trap_name, pair.trap_description)
            decoy = Decoy(
                event_name=pair.original,
                related_event=pair.trap_name,
                event_ids=[],
                note=f"Different actions: {pair.trap_description}",
            )
            self.decoys.append((decoy, []))

    def _plant_renames(self) -> None:
        in_pairs = {e.event_name for e, _ in [*self.issues, *self.decoys]}
        pool = [r for r in shop.RENAMES[self.split] if r.event not in in_pairs]
        for rename in self.rng.sample(pool, N_RENAMES):
            spec, makers = self.templates[rename.event]
            if rename.param is None:
                del self.templates[rename.event]
                spec.name, spec.description = rename.new_name, rename.description
                self.templates[rename.new_name] = shop.EventTemplate(spec, makers)
                event, param, old = rename.new_name, None, rename.event
            else:
                param_spec = spec.param(rename.param)
                param_spec.name, param_spec.description = rename.new_name, rename.description
                makers[rename.new_name] = makers.pop(rename.param)
                event, param, old = rename.event, rename.new_name, rename.param
            self._record(
                IssueType.UNCLEAR_NAMING, event, [], param_name=param, note=f"Was '{old}'."
            )

    # --- events ---

    def _emit_valid_events(self) -> None:
        for spec, makers in self.templates.values():
            for _ in range(self.rng.randint(10, 14)):
                ads = self.rng.choice(["granted", "granted", "denied"])
                params, shared = {}, {}
                for param in spec.parameters:
                    if ConsentType.ADS in param.required_consent and ads == "denied":
                        continue
                    if param.required or self.rng.random() < 0.4:
                        params[param.name] = makers[param.name](self.rng, shared)
                self._add_row(spec.name, params, ads)

    def _add_row(self, event: str, params: dict[str, Any], ads: str = "granted") -> int:
        self.rows.append(
            {
                "event_name": event,
                "timestamp": START + timedelta(seconds=self.rng.randint(0, 5 * 86400)),
                "user_pseudo_id": f"{self.rng.randint(10**9, 10**10 - 1)}",
                "consent": {"analytics_storage": "granted", "ad_storage": ads},
                "params": params,
            }
        )
        return len(self.rows) - 1

    # --- event issues ---

    def _plant_bad_values(self) -> None:
        pool = [b for b in shop.BAD_VALUES[self.split] if self._exists(b.event, b.param)]
        for bad in self.rng.sample(pool, N_BAD_VALUES):
            rows = self._take_rows(bad.event)
            for i in rows:
                self.rows[i]["params"][bad.param] = bad.value
            self._record(
                IssueType.SUSPICIOUS_VALUE,
                bad.event,
                rows,
                param_name=bad.param,
                note=f"Valid type but meaningless value: {bad.value!r}.",
            )

    def _plant_decoys(self) -> None:
        for decoy in shop.DECOYS[self.split]:
            clash = decoy.param and (decoy.event, decoy.param) in self.used_params
            if clash or not self._exists(decoy.event, decoy.param):
                continue
            rows = self._take_rows(decoy.event, count=1)
            for i in rows:
                self.rows[i]["params"].update(decoy.params)
                if decoy.deny_consent:
                    self.rows[i]["consent"] = {
                        "analytics_storage": "denied",
                        "ad_storage": "denied",
                    }
            if decoy.param:
                self.used_params.add((decoy.event, decoy.param))
            entry = Decoy(
                event_name=decoy.event, param_name=decoy.param, event_ids=[], note=decoy.note
            )
            self.decoys.append((entry, rows))

    def _plant_twin_values(self) -> None:
        twins = self.rng.sample(shop.TWIN_VALUES[self.split], N_TRAP_VALUES + N_REAL_VALUES)
        for n, twin in enumerate(twins):
            is_trap = n < N_TRAP_VALUES
            # Always one event, so the number of events does not tell the twins apart.
            rows = self._take_rows(twin.event, count=1)
            params = self.rows[rows[0]]["params"]
            params.update(twin.trap if is_trap else twin.real)
            for name in [k for k, v in params.items() if v is None]:
                del params[name]
            if is_trap:
                self.used_params.add((twin.event, twin.param))
                decoy = Decoy(
                    event_name=twin.event,
                    param_name=twin.param,
                    event_ids=[],
                    note=f"Fine. Plan: {twin.description}",
                )
                self.decoys.append((decoy, rows))
            else:
                self._record(
                    IssueType.SUSPICIOUS_VALUE,
                    twin.event,
                    rows,
                    param_name=twin.param,
                    note=f"Impossible value: {twin.real[twin.param]!r}. Plan: {twin.description}",
                )

    def _plant_consent(self) -> None:
        event = self.rng.choice([s.name for s in self._specs() if s.required_consent])
        rows = self._take_rows(event)
        for i in rows:
            self.rows[i]["consent"]["analytics_storage"] = "denied"
        self._record(
            IssueType.CONSENT_VIOLATION, event, rows, note="Sent with analytics_storage denied."
        )

        event = self.rng.choice([s.name for s in self._specs() if s.param("gclid")])
        rows = self._take_rows(event)
        for i in rows:
            self.rows[i]["consent"]["ad_storage"] = "denied"
            self.rows[i]["params"]["gclid"] = self.templates[event].makers["gclid"](self.rng, {})
        self._record(
            IssueType.CONSENT_VIOLATION,
            event,
            rows,
            param_name="gclid",
            note="gclid sent with ad_storage denied.",
        )

    def _pick_param(self, eligible: Any) -> tuple[str, ParamSpec]:
        options = [
            (spec.name, param)
            for spec in self._specs()
            for param in spec.parameters
            if param.required
            and eligible(param)
            and (spec.name, param.name) not in self.used_params
            and self.exact_per_event.get(spec.name, 0) < MAX_EXACT_PER_EVENT
        ]
        return self.rng.choice(options)

    def _plant_exact_params(self) -> None:
        for _ in range(N_MISSING):
            event, param = self._pick_param(lambda p: True)
            rows = self._take_rows(event)
            for i in rows:
                del self.rows[i]["params"][param.name]
            self._record(
                IssueType.MISSING_PARAMETER,
                event,
                rows,
                param_name=param.name,
                note="Required parameter not sent.",
            )

        for _ in range(N_WRONG_TYPE):
            event, param = self._pick_param(lambda p: p.type is not ParamType.STRING)
            rows = self._take_rows(event)
            for i in rows:
                # The classic tagging bug: numbers and booleans sent as text.
                params = self.rows[i]["params"]
                params[param.name] = str(params[param.name]).lower()
            self._record(
                IssueType.WRONG_TYPE,
                event,
                rows,
                param_name=param.name,
                note=f"{param.type.value} sent as a string.",
            )

        for _ in range(N_INVALID):
            event, param = self._pick_param(lambda p: p.allowed_values)
            rows = self._take_rows(event)
            for i in rows:
                params = self.rows[i]["params"]
                params[param.name] = params[param.name].swapcase()
            self._record(
                IssueType.INVALID_VALUE,
                event,
                rows,
                param_name=param.name,
                note="Wrong letter case, so the value is not in the allowed list.",
            )

    def _plant_undocumented(self) -> None:
        name, value = self.rng.choice(shop.UNDOCUMENTED_PARAMS)
        event = self.rng.choice(self._specs()).name
        rows = self._take_rows(event)
        for i in rows:
            self.rows[i]["params"][name] = value
        self._record(
            IssueType.UNDOCUMENTED_PARAMETER,
            event,
            rows,
            param_name=name,
            note="Parameter is not in the plan.",
        )

        event = self.rng.choice(shop.UNDOCUMENTED_EVENTS)
        rows = [self._add_row(event, {}) for _ in range(self.rng.randint(1, 2))]
        self._record(IssueType.UNDOCUMENTED_EVENT, event, rows, note="Event is not in the plan.")

    # --- output ---

    def _finish(self) -> Dataset:
        # Sort by time and shuffle the plan, so position says nothing about what was planted.
        order = sorted(range(len(self.rows)), key=lambda i: (self.rows[i]["timestamp"], i))
        ids = {row: f"evt_{n:04d}" for n, row in enumerate(order, start=1)}
        events = [
            Event(
                **{
                    **self.rows[i],
                    "event_id": ids[i],
                    "timestamp": self.rows[i]["timestamp"].isoformat() + "Z",
                }
            )
            for i in order
        ]
        specs = self._specs()
        self.rng.shuffle(specs)

        def with_ids(entries: list[tuple[Any, list[int]]]) -> list[Any]:
            return [
                e.model_copy(update={"event_ids": sorted(ids[r] for r in rows)})
                for e, rows in entries
            ]

        key = AnswerKey(
            dataset=self.name,
            seed=self.seed,
            split=self.split,
            issues=with_ids(self.issues),
            decoys=with_ids(self.decoys),
        )
        return Dataset(TrackingPlan(name="Outdoor shop", events=specs), events, key)


def build_dataset(name: str, seed: int, split: Split) -> Dataset:
    return _Builder(name, seed, split).build()


def _dump(model: BaseModel) -> str:
    return model.model_dump_json(indent=2) + "\n"


def write_dataset(dataset: Dataset, data_dir: Path, keys_dir: Path) -> None:
    folder = data_dir / dataset.key.dataset
    folder.mkdir(parents=True, exist_ok=True)
    keys_dir.mkdir(parents=True, exist_ok=True)
    # One event per line keeps the file readable and diffs small.
    lines = ",\n".join("  " + e.model_dump_json() for e in dataset.events)
    files = {
        folder / "plan.json": _dump(dataset.plan),
        folder / "events.json": f"[\n{lines}\n]\n",
        keys_dir / f"{dataset.key.dataset}.json": _dump(dataset.key),
    }
    for path, content in files.items():
        path.write_text(content, encoding="utf-8", newline="\n")


def main() -> None:
    for name, (seed, split) in DATASETS.items():
        dataset = build_dataset(name, seed, split)
        write_dataset(dataset, DATA_DIR, KEYS_DIR)
        print(
            f"{name}: {len(dataset.plan.events)} planned events, {len(dataset.events)} collected, "
            f"{len(dataset.key.issues)} issues, {len(dataset.key.decoys)} decoys"
        )


if __name__ == "__main__":
    main()
