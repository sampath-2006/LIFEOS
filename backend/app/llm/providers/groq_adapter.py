"""Groq LLM inference adapter isolated behind BaseLLMProvider (SRS §6.1, OD-11)."""

import json
import time
from collections.abc import Sequence
from typing import Any

from groq import APIConnectionError, APIStatusError, APITimeoutError, AsyncGroq, RateLimitError
from pydantic import BaseModel, ValidationError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.llm.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMProviderError,
    LLMResponse,
    LLMUsage,
    ProviderCapabilities,
)

_DEFAULT_GROQ_CAPABILITIES = ProviderCapabilities(
    context_window=131_072,
    native_tool_calling=True,
    structured_output=True,
    streaming=True,
)


def _strip_code_fences(raw_text: str) -> str:
    """Remove accidental markdown ```json fences around JSON responses."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


class GroqAdapter(BaseLLMProvider):
    """Concrete Groq adapter using AsyncGroq with bounded retries and strict timeouts."""

    provider_name = "groq"

    def __init__(
        self,
        *,
        api_key: str | None,
        model_id: str,
        timeout_seconds: float = 20.0,
        default_temperature: float = 0.2,
        capabilities: ProviderCapabilities = _DEFAULT_GROQ_CAPABILITIES,
        client: AsyncGroq | None = None,
    ) -> None:
        self.model_id = model_id
        self.capabilities = capabilities
        self._timeout_seconds = timeout_seconds
        self._default_temperature = default_temperature
        self._api_key = api_key
        self._client = client

    def _get_client(self) -> AsyncGroq:
        if self._client is not None:
            return self._client
        if not self._api_key:
            raise LLMProviderError(
                "GROQ_API_KEY is not configured on the backend.",
                error_category="unconfigured",
            )
        self._client = AsyncGroq(api_key=self._api_key, timeout=self._timeout_seconds)
        return self._client

    @retry(
        retry=retry_if_exception_type((APIConnectionError, APITimeoutError, RateLimitError)),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=3.0),
        stop=stop_after_attempt(2),
        reraise=True,
    )
    async def _create_completion(self, **kwargs: Any) -> Any:
        client = self._get_client()
        return await client.chat.completions.create(**kwargs)

    async def _call_groq(
        self,
        messages: Sequence[LLMMessage],
        *,
        temperature: float | None,
        max_tokens: int | None,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        payload_messages = [{"role": msg.role, "content": msg.content} for msg in messages]
        request_kwargs: dict[str, Any] = {
            "model": self.model_id,
            "messages": payload_messages,
            "temperature": self._default_temperature if temperature is None else temperature,
        }
        if max_tokens is not None:
            request_kwargs["max_tokens"] = max_tokens
        if response_format is not None:
            request_kwargs["response_format"] = response_format

        started = time.perf_counter()
        try:
            completion = await self._create_completion(**request_kwargs)
        except LLMProviderError:
            raise
        except RateLimitError as exc:
            raise LLMProviderError(
                "Groq rate limit reached; please retry shortly.",
                error_category="rate_limit",
            ) from exc
        except APITimeoutError as exc:
            raise LLMProviderError(
                "Groq request timed out.",
                error_category="timeout",
            ) from exc
        except (APIConnectionError, APIStatusError) as exc:
            raise LLMProviderError(
                f"Groq inference error: {exc}",
                error_category="provider_unavailable",
            ) from exc

        latency_ms = max(1, int((time.perf_counter() - started) * 1000))
        choice = completion.choices[0]
        content = choice.message.content or ""
        usage = getattr(completion, "usage", None)
        return LLMResponse(
            content=content,
            provider=self.provider_name,
            model_id=self.model_id,
            usage=LLMUsage(
                prompt_tokens=getattr(usage, "prompt_tokens", None),
                completion_tokens=getattr(usage, "completion_tokens", None),
                latency_ms=latency_ms,
            ),
        )

    async def chat_complete(
        self,
        messages: Sequence[LLMMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        """Execute a Groq chat completion."""
        return await self._call_groq(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    async def structured_output[SchemaT: BaseModel](
        self,
        messages: Sequence[LLMMessage],
        schema: type[SchemaT],
        *,
        temperature: float | None = None,
    ) -> tuple[SchemaT, LLMResponse]:
        """Request JSON output from Groq and strictly validate against ``schema``."""
        schema_json = json.dumps(schema.model_json_schema())
        augmented = [
            *messages,
            LLMMessage(
                role="system",
                content=(
                    "Respond strictly with a single valid JSON object matching this JSON Schema: "
                    f"{schema_json}"
                ),
            ),
        ]
        response = await self._call_groq(
            augmented,
            temperature=0.0 if temperature is None else temperature,
            max_tokens=1024,
            response_format={"type": "json_object"},
        )
        raw_json = _strip_code_fences(response.content)
        try:
            parsed = schema.model_validate_json(raw_json)
        except ValidationError as exc:
            raise LLMProviderError(
                "LLM returned malformed structured output.",
                error_category="invalid_output",
            ) from exc
        return parsed, response
