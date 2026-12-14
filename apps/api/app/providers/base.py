from collections.abc import AsyncIterator
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProviderErrorCode(StrEnum):
    CONFIGURATION = "configuration"
    INVALID_REQUEST = "invalid_request"
    AUTHENTICATION = "authentication"
    RATE_LIMIT = "rate_limit"
    UNAVAILABLE = "unavailable"
    TIMEOUT = "timeout"
    NETWORK = "network"
    INVALID_RESPONSE = "invalid_response"
    UNKNOWN = "unknown"


class DeliveryState(StrEnum):
    NOT_DISPATCHED = "not_dispatched"
    RESPONSE_RECEIVED = "response_received"
    UNKNOWN = "unknown"


class ProviderError(RuntimeError):
    """Safe client message plus internal classification; never implies retry safety."""

    def __init__(
        self, message: str, *, code: ProviderErrorCode = ProviderErrorCode.UNKNOWN,
        http_status: int | None = None, retry_after_seconds: float | None = None,
        delivery_state: DeliveryState = DeliveryState.UNKNOWN,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.http_status = http_status
        self.retry_after_seconds = retry_after_seconds
        self.delivery_state = delivery_state


def classify_http_status_error(status: int, *, retry_after: float | None = None) -> ProviderError:
    """Map provider HTTP error codes to safe, actionable errors without leaking raw response bodies."""
    if status in {401, 403}:
        return ProviderError(
            f"Authentication failed at model provider (HTTP {status}). Verify your API key.",
            code=ProviderErrorCode.AUTHENTICATION,
            http_status=status,
            retry_after_seconds=retry_after,
            delivery_state=DeliveryState.RESPONSE_RECEIVED,
        )
    if status == 402:
        return ProviderError(
            "Provider billing quota exhausted or payment required (HTTP 402).",
            code=ProviderErrorCode.RATE_LIMIT,
            http_status=status,
            retry_after_seconds=retry_after,
            delivery_state=DeliveryState.RESPONSE_RECEIVED,
        )
    if status == 429:
        return ProviderError(
            "Provider rate limit or quota exceeded (HTTP 429). Retry shortly or check account quota.",
            code=ProviderErrorCode.RATE_LIMIT,
            http_status=status,
            retry_after_seconds=retry_after,
            delivery_state=DeliveryState.RESPONSE_RECEIVED,
        )
    if status == 404:
        return ProviderError(
            "Requested model was not found or is unavailable at the provider (HTTP 404).",
            code=ProviderErrorCode.INVALID_REQUEST,
            http_status=status,
            retry_after_seconds=retry_after,
            delivery_state=DeliveryState.RESPONSE_RECEIVED,
        )
    if status in {400, 413, 422}:
        return ProviderError(
            f"The model provider rejected the request parameters or payload (HTTP {status}).",
            code=ProviderErrorCode.INVALID_REQUEST,
            http_status=status,
            retry_after_seconds=retry_after,
            delivery_state=DeliveryState.RESPONSE_RECEIVED,
        )
    if status >= 500:
        return ProviderError(
            f"The model provider is temporarily unavailable (HTTP {status}).",
            code=ProviderErrorCode.UNAVAILABLE,
            http_status=status,
            retry_after_seconds=retry_after,
            delivery_state=DeliveryState.RESPONSE_RECEIVED,
        )
    return ProviderError(
        f"The model provider returned HTTP {status}.",
        code=ProviderErrorCode.UNKNOWN,
        http_status=status,
        retry_after_seconds=retry_after,
        delivery_state=DeliveryState.RESPONSE_RECEIVED,
    )


class CompletionRequest(BaseModel):
    prompt: str
    model_id: str
    capability_name: str
    max_output_tokens: int = Field(default=2048, ge=1, le=8192)
    system_prompt: str | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    json_mode: bool = False
    messages: list[dict[str, str]] | None = None


class TokenUsage(BaseModel):
    """Absent provider measurements remain None; never invent zero usage."""

    model_config = ConfigDict(frozen=True)
    input_tokens: int | None = Field(default=None, ge=0, strict=True)
    output_tokens: int | None = Field(default=None, ge=0, strict=True)
    total_tokens: int | None = Field(default=None, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_total(self) -> "TokenUsage":
        if self.total_tokens is not None and self.total_tokens < (self.input_tokens or 0) + (self.output_tokens or 0):
            raise ValueError("Total tokens cannot be smaller than known input/output tokens.")
        return self


class CompletionResult(BaseModel):
    text: str
    usage: TokenUsage = Field(default_factory=TokenUsage)
    provider_request_id: str | None = None
    reported_model_id: str | None = None
    finish_reason: str | None = None
    is_mock: bool = False


class ProviderAdapter(Protocol):
    key: str

    async def complete(self, request: CompletionRequest) -> CompletionResult: ...
