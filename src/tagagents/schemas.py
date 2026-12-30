"""Data models shared by the whole project: inputs (plan, events) and output (report)."""

from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator


class StrictModel(BaseModel):
    """Rejects unknown fields, so a typo in a tracking plan fails loudly."""

    model_config = ConfigDict(extra="forbid")


# --- Input: tracking plan ---------------------------------------------------


class ParamType(StrEnum):
    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"

    def matches(self, value: object) -> bool:
        """Strict JSON type check. An integer is a valid number; a boolean is neither."""
        if self is ParamType.BOOLEAN:
            return isinstance(value, bool)
        if isinstance(value, bool):
            return False
        if self is ParamType.STRING:
            return isinstance(value, str)
        if self is ParamType.INTEGER:
            return isinstance(value, int)
        return isinstance(value, int | float)


class ConsentType(StrEnum):
    ANALYTICS = "analytics_storage"
    ADS = "ad_storage"


class ParamSpec(StrictModel):
    name: str
    type: ParamType
    description: str
    required: bool = True
    allowed_values: list[str] | None = None
    required_consent: list[ConsentType] = Field(
        default_factory=list,
        description="Consent that must be granted for this parameter to be sent.",
    )

    @model_validator(mode="after")
    def _allowed_values_need_string(self) -> Self:
        if self.allowed_values is not None and self.type is not ParamType.STRING:
            raise ValueError(f"{self.name}: allowed_values is only supported for strings")
        return self


class EventSpec(StrictModel):
    name: str
    description: str
    parameters: list[ParamSpec]
    required_consent: list[ConsentType] = Field(
        default_factory=list,
        description="Consent that must be granted for this event to be sent.",
    )

    @model_validator(mode="after")
    def _unique_params(self) -> Self:
        names = [p.name for p in self.parameters]
        if len(names) != len(set(names)):
            raise ValueError(f"{self.name}: duplicate parameter names")
        return self

    def param(self, name: str) -> ParamSpec | None:
        return next((p for p in self.parameters if p.name == name), None)


class TrackingPlan(StrictModel):
    name: str
    events: list[EventSpec]

    @model_validator(mode="after")
    def _unique_events(self) -> Self:
        names = [e.name for e in self.events]
        if len(names) != len(set(names)):
            raise ValueError("duplicate event names in tracking plan")
        return self

    def event(self, name: str) -> EventSpec | None:
        return next((e for e in self.events if e.name == name), None)


# --- Input: collected events ------------------------------------------------

ConsentStatus = Literal["granted", "denied"]


class ConsentState(BaseModel):
    analytics_storage: ConsentStatus
    ad_storage: ConsentStatus

    def allows(self, required: list[ConsentType]) -> bool:
        return all(getattr(self, c.value) == "granted" for c in required)


class Event(BaseModel):
    """One GA4-style event. `params` accepts any JSON: bad values are what we audit."""

    event_id: str
    event_name: str
    timestamp: str
    user_pseudo_id: str
    consent: ConsentState
    params: dict[str, JsonValue]


# --- Output: report ---------------------------------------------------------


class IssueType(StrEnum):
    # Exact: decided by plain code.
    MISSING_PARAMETER = "missing_parameter"
    WRONG_TYPE = "wrong_type"
    INVALID_VALUE = "invalid_value"
    CONSENT_VIOLATION = "consent_violation"
    UNDOCUMENTED_PARAMETER = "undocumented_parameter"
    UNDOCUMENTED_EVENT = "undocumented_event"
    # Judgment: decided by the LLM.
    UNCLEAR_NAMING = "unclear_naming"
    LIKELY_DUPLICATE = "likely_duplicate"
    SUSPICIOUS_VALUE = "suspicious_value"

    @property
    def is_exact(self) -> bool:
        return self not in JUDGMENT_TYPES


JUDGMENT_TYPES = frozenset(
    {IssueType.UNCLEAR_NAMING, IssueType.LIKELY_DUPLICATE, IssueType.SUSPICIOUS_VALUE}
)


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


IssueKey = tuple[IssueType, frozenset[str], str | None]


def issue_key(
    issue_type: IssueType, event_name: str, param_name: str | None, related_event: str | None
) -> IssueKey:
    """Identity of an issue. Two findings with the same key are the same issue.

    Event names are a set because "A duplicates B" and "B duplicates A" are one issue.
    """
    names = frozenset({event_name, related_event} - {None})
    return issue_type, names, param_name


class Finding(StrictModel):
    """One issue, grouped over every event that shows it."""

    issue_type: IssueType
    event_name: str
    param_name: str | None = None
    related_event: str | None = Field(
        default=None, description="The other event, for likely duplicates."
    )
    severity: Severity
    evidence: str
    event_ids: list[str] = Field(
        default_factory=list, description="Events that show the issue. Empty for plan issues."
    )
    suggested_fix: str
    business_impact: str | None = None

    @property
    def key(self) -> IssueKey:
        return issue_key(self.issue_type, self.event_name, self.param_name, self.related_event)


class Gap(StrictModel):
    """Part of the audit that could not be completed, shown in the report."""

    task_id: str
    event_names: list[str]
    attempts: int
    error: str


class AuditReport(StrictModel):
    plan_name: str
    events_audited: int
    findings: list[Finding]
    gaps: list[Gap] = Field(default_factory=list)
