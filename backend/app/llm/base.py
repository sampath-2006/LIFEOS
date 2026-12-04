"""Abstract BaseLLMProvider contract and capability descriptors (SDD §5.1, §6.2)."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel


@dataclass(frozen=True)
class ProviderCapabilities:
    """Declares feature support for an LLM provider/model pair."""

    context_window: int
    native_tool_calling: bool
    structured_output: bool
    streaming: bool


@dataclass(frozen=True)
class LLMMessage:
    """Normalized chat message passed across LLM provider adapters."""

    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class LLMUsage:
    """Token and latency telemetry returned by an LLM call."""

    prompt_tokens: int | None
    completion_tokens: int | None
    latency_ms: int


@dataclass(frozen=True)
class LLMResponse:
    """Normalized text completion response from any LLM provider."""

    content: str
    provider: str
    model_id: str
    usage: LLMUsage


class LLMProviderError(Exception):
    """Normalized error raised when an LLM provider is unconfigured, throttled, or down."""

    def __init__(self, message: str, *, error_category: str = "provider_unavailable") -> None:
        super().__init__(message)
        self.error_category = error_category


class BaseLLMProvider(ABC):
    """Provider-independent LLM interface; core agent logic depends only on this."""

    provider_name: str
    model_id: str
    capabilities: ProviderCapabilities

    @abstractmethod
    async def chat_complete(
        self,
        messages: Sequence[LLMMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        """Execute a standard chat completion request."""

    @abstractmethod
    async def structured_output[SchemaT: BaseModel](
        self,
        messages: Sequence[LLMMessage],
        schema: type[SchemaT],
        *,
        temperature: float | None = None,
    ) -> tuple[SchemaT, LLMResponse]:
        """Execute a completion constrained to a Pydantic JSON schema."""
