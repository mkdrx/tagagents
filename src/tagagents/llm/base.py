"""The only model interface the workflow knows about."""

from typing import Protocol

from pydantic import BaseModel, Field

from tagagents.trace import current_step_number


class LLMError(Exception):
    """Permanent failure, such as an invalid API key. Not worth retrying."""


class TransientLLMError(LLMError):
    """Rate limit, timeout or server error. A retry may work."""


class BadOutputError(LLMError):
    """The model answered, but not with valid JSON for the schema. A retry may work."""


RETRYABLE = (TransientLLMError, BadOutputError)


class LLMCall(BaseModel):
    """Usage of one call. Failed answers are recorded too, because they are billed."""

    purpose: str  # name of the requested output schema
    input_tokens: int
    output_tokens: int  # includes thinking tokens, which are billed as output
    seconds: float
    # The recorded step that made the call. None when the run is not being recorded.
    step: int | None = Field(default_factory=current_step_number)


class LLMClient(Protocol):
    calls: list[LLMCall]

    def generate[T: BaseModel](self, system: str, prompt: str, schema: type[T]) -> T:
        """Return an answer that validates against `schema`, or raise an LLMError."""
        ...
