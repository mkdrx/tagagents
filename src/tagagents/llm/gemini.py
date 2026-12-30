"""Gemini implementation of LLMClient."""

import time

import httpx2
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from tagagents.config import Settings
from tagagents.llm.base import BadOutputError, LLMCall, LLMError, TransientLLMError
from tagagents.llm.limiter import RateLimiter
from tagagents.trace import add_throttled

TIMEOUT_MS = 90_000


class GeminiClient:
    def __init__(
        self,
        settings: Settings,
        client: genai.Client | None = None,
        limiter: RateLimiter | None = None,
    ) -> None:
        self.model = settings.gemini_model
        self.calls: list[LLMCall] = []
        self.seconds_throttled = 0.0
        self.daily_quota_reached = False
        self._limiter = limiter or RateLimiter(settings.gemini_rpm)
        self._client = client or genai.Client(
            api_key=settings.gemini_api_key.get_secret_value(),
            http_options=types.HttpOptions(
                timeout=TIMEOUT_MS,
                # One attempt only: LangGraph owns the retries. Two layers would multiply.
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    def generate[T: BaseModel](self, system: str, prompt: str, schema: type[T]) -> T:
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
        )
        response = self._request(prompt, config, purpose=schema.__name__)
        try:
            return schema.model_validate_json(response.text or "")
        except ValidationError as exc:
            raise _bad_output(schema, exc) from exc

    def _request(
        self,
        contents: str,
        config: types.GenerateContentConfig,
        purpose: str,
    ) -> types.GenerateContentResponse:
        """One API call: waits for quota, translates errors and records the usage."""
        waited = self._limiter.acquire()
        self.seconds_throttled += waited
        add_throttled(waited)
        started = time.perf_counter()
        try:
            response = self._client.models.generate_content(
                model=self.model, contents=contents, config=config
            )
        except errors.APIError as exc:
            if exc.code == 429 and "per day" in str(exc):
                self.daily_quota_reached = True  # retrying cannot help until tomorrow
                raise LLMError("Gemini daily request quota reached") from exc
            retryable = exc.code == 429 or exc.code >= 500
            kind = TransientLLMError if retryable else LLMError
            raise kind(f"Gemini error {exc.code}: {exc.message}") from exc
        except httpx2.TransportError as exc:  # timeouts and dropped connections
            raise TransientLLMError(f"Gemini connection failed: {type(exc).__name__}") from exc

        usage = response.usage_metadata
        self.calls.append(
            LLMCall(
                purpose=purpose,
                input_tokens=(usage and usage.prompt_token_count) or 0,
                output_tokens=((usage and usage.candidates_token_count) or 0)
                + ((usage and usage.thoughts_token_count) or 0),
                seconds=time.perf_counter() - started,
            )
        )
        return response


def _bad_output(schema: type[BaseModel], exc: ValidationError) -> BadOutputError:
    return BadOutputError(
        f"Gemini returned invalid {schema.__name__}: {exc.error_count()} error(s)"
    )
