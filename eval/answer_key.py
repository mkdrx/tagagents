"""Answer key models. They live outside `tagagents` so the workflow cannot import them."""

from typing import Literal

from pydantic import BaseModel, Field, computed_field

from tagagents.schemas import IssueKey, IssueType, issue_key


class PlantedIssue(BaseModel):
    issue_type: IssueType
    event_name: str
    param_name: str | None = None
    related_event: str | None = None
    event_ids: list[str] = []
    note: str

    @computed_field
    @property
    def category(self) -> Literal["exact", "judgment"]:
        return "exact" if self.issue_type.is_exact else "judgment"

    @property
    def key(self) -> IssueKey:
        return issue_key(self.issue_type, self.event_name, self.param_name, self.related_event)


class Decoy(BaseModel):
    """Valid data that looks wrong. Reporting it is a false alarm."""

    event_name: str
    param_name: str | None = None
    # Only for two events that look like duplicates. Left out of the file when unused.
    related_event: str | None = Field(default=None, exclude_if=lambda v: v is None)
    event_ids: list[str]
    note: str


class AnswerKey(BaseModel):
    dataset: str
    seed: int
    split: Literal["dev", "test", "tune", "hard"]
    issues: list[PlantedIssue]
    decoys: list[Decoy]
