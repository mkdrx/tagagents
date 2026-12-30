"""A scripted model for tests: no network, no API key, same answer every time."""

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from tagagents.llm.base import LLMCall


class FakeLLM:
    """`handlers` maps an output schema to a function that receives the prompt.

    A handler returns an answer or raises an LLMError. A schema with no handler gets an
    empty answer.
    """

    def __init__(
        self,
        handlers: dict[type[BaseModel], Callable[[str], BaseModel]] | None = None,
    ) -> None:
        self.handlers = handlers or {}
        self.calls: list[LLMCall] = []
        self.prompts: list[tuple[type[BaseModel], str]] = []

    def generate(self, system: str, prompt: str, schema: type[BaseModel]) -> Any:
        self.prompts.append((schema, prompt))
        self.calls.append(
            LLMCall(purpose=schema.__name__, input_tokens=100, output_tokens=10, seconds=0.0)
        )
        handler = self.handlers.get(schema)
        return handler(prompt) if handler else schema()

    def count(self, schema: type[BaseModel]) -> int:
        return sum(s is schema for s, _ in self.prompts)
