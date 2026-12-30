"""The Gemini client with a stubbed SDK: no network, no API key."""

from types import SimpleNamespace

import httpx2
import pytest
from google.genai import errors
from pydantic import BaseModel

from tagagents.config import Settings
from tagagents.llm import BadOutputError, LLMError, TransientLLMError
from tagagents.llm.gemini import GeminiClient


class Answer(BaseModel):
    text: str


def client(outcome) -> GeminiClient:
    def generate_content(**_):
        if isinstance(outcome, Exception):
            raise outcome
        usage = SimpleNamespace(
            prompt_token_count=10, candidates_token_count=5, thoughts_token_count=7
        )
        return SimpleNamespace(text=outcome, usage_metadata=usage)

    settings = Settings(_env_file=None, gemini_api_key="fake")
    stub = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    return GeminiClient(settings, client=stub)


def test_daily_quota_is_not_retried():
    error = errors.ClientError(429, {"error": {"message": "requests per day limit exceeded"}})
    llm = client(error)
    with pytest.raises(LLMError) as caught:
        llm.generate("s", "p", Answer)
    assert type(caught.value) is LLMError
    assert llm.daily_quota_reached


def test_valid_answer_and_usage():
    llm = client('{"text": "hi"}')
    assert llm.generate("s", "p", Answer) == Answer(text="hi")
    assert (llm.calls[0].input_tokens, llm.calls[0].output_tokens) == (10, 12)


@pytest.mark.parametrize("text", [None, "", "not json", '{"wrong": 1}', '{"text": "cut o'])
def test_bad_output_is_retryable_and_still_counted(text):
    llm = client(text)
    with pytest.raises(BadOutputError):
        llm.generate("s", "p", Answer)
    assert len(llm.calls) == 1


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (errors.ClientError(429, {}), TransientLLMError),
        (errors.ServerError(503, {}), TransientLLMError),
        (httpx2.ReadTimeout("slow"), TransientLLMError),
        (errors.ClientError(400, {}), LLMError),
        (errors.ClientError(403, {}), LLMError),
    ],
)
def test_error_mapping(error, expected):
    with pytest.raises(LLMError) as caught:
        client(error).generate("s", "p", Answer)
    assert type(caught.value) is expected
