import httpx
import pytest

from app.providers.base import CompletionRequest, ProviderError
from app.providers.openai_compatible import OpenAICompatibleAdapter

REQUEST = CompletionRequest(prompt="Explain routing", model_id="test-model", capability_name="Test")


def mock_provider(monkeypatch: pytest.MonkeyPatch, handler) -> OpenAICompatibleAdapter:
    client_class = httpx.AsyncClient
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: client_class(transport=transport, **kwargs))
    return OpenAICompatibleAdapter(api_key="test-key", base_url="https://provider.example/v1")


async def test_valid_completion(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request):
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-key"
        return httpx.Response(200, json={"choices": [{"message": {"content": "A useful answer"}}]})

    result = await mock_provider(monkeypatch, handler).complete(REQUEST)
    assert result.text == "A useful answer"


@pytest.mark.parametrize("body", [{}, {"choices": []}, {"choices": [None]}])
async def test_malformed_response(monkeypatch: pytest.MonkeyPatch, body) -> None:
    adapter = mock_provider(monkeypatch, lambda request: httpx.Response(200, json=body))
    with pytest.raises(ProviderError, match="invalid response"):
        await adapter.complete(REQUEST)


@pytest.mark.parametrize("content", [None, "", "   ", ["unexpected"]])
async def test_missing_answer(monkeypatch: pytest.MonkeyPatch, content) -> None:
    adapter = mock_provider(monkeypatch, lambda request: httpx.Response(200, json={"choices": [{"message": {"content": content}}]}))
    with pytest.raises(ProviderError, match="empty answer"):
        await adapter.complete(REQUEST)


async def test_invalid_json(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = mock_provider(monkeypatch, lambda request: httpx.Response(200, text="not JSON"))
    with pytest.raises(ProviderError, match="invalid response"):
        await adapter.complete(REQUEST)


@pytest.mark.parametrize("status", [401, 429, 503])
async def test_http_error_does_not_expose_response_body(monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    adapter = mock_provider(monkeypatch, lambda request: httpx.Response(status, text="sensitive-provider-details"))
    with pytest.raises(ProviderError) as caught:
        await adapter.complete(REQUEST)
    assert str(status) in str(caught.value)
    assert "sensitive-provider-details" not in str(caught.value)


@pytest.mark.parametrize("error_type", [httpx.ReadTimeout, httpx.ConnectError])
async def test_network_failure(monkeypatch: pytest.MonkeyPatch, error_type) -> None:
    def handler(request):
        raise error_type("sensitive-network-details", request=request)

    with pytest.raises(ProviderError) as caught:
        await mock_provider(monkeypatch, handler).complete(REQUEST)
    assert "sensitive-network-details" not in str(caught.value)


async def test_usage_and_response_metadata_are_normalized(monkeypatch: pytest.MonkeyPatch) -> None:
    body = {"choices": [{"message": {"content": "answer"}, "finish_reason": "stop"}],
            "model": "model-v2", "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
    adapter = mock_provider(monkeypatch, lambda request: httpx.Response(200, json=body, headers={"x-request-id": "req-test"}))
    result = await adapter.complete(REQUEST)
    assert result.usage.model_dump() == {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}
    assert result.provider_request_id == "req-test"
    assert result.reported_model_id == "model-v2"
    assert result.finish_reason == "stop"
    assert result.is_mock is False


@pytest.mark.parametrize("usage", [None, {}, "invalid", {"prompt_tokens": True, "completion_tokens": -1, "total_tokens": "20"}])
async def test_unknown_usage_is_not_invented_as_zero(monkeypatch: pytest.MonkeyPatch, usage) -> None:
    body = {"choices": [{"message": {"content": "answer"}}], "usage": usage}
    result = await mock_provider(monkeypatch, lambda request: httpx.Response(200, json=body)).complete(REQUEST)
    assert all(value is None for value in result.usage.model_dump().values())


async def test_inconsistent_total_usage_is_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    body = {"choices": [{"message": {"content": "answer"}}], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 1}}
    result = await mock_provider(monkeypatch, lambda request: httpx.Response(200, json=body)).complete(REQUEST)
    assert result.usage.input_tokens == 10
    assert result.usage.total_tokens is None


@pytest.mark.parametrize("status,code", [(400, "invalid_request"), (401, "authentication"), (429, "rate_limit"), (503, "unavailable")])
async def test_failures_have_categories_and_retry_metadata_but_do_not_retry(monkeypatch: pytest.MonkeyPatch, status: int, code: str) -> None:
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(status, text="private-provider-detail", headers={"retry-after": "12"})
    with pytest.raises(ProviderError) as caught:
        await mock_provider(monkeypatch, handler).complete(REQUEST)
    assert caught.value.code.value == code
    assert caught.value.retry_after_seconds == 12
    assert caught.value.delivery_state.value == "response_received"
    assert "private-provider-detail" not in str(caught.value)
    assert len(calls) == 1


async def test_timeout_has_unknown_delivery_outcome(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request):
        raise httpx.ReadTimeout("private", request=request)
    with pytest.raises(ProviderError) as caught:
        await mock_provider(monkeypatch, handler).complete(REQUEST)
    assert caught.value.code.value == "timeout"
    assert caught.value.delivery_state.value == "unknown"


async def test_direct_live_adapter_requires_credentials_before_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected_client(**kwargs):
        pytest.fail("Missing credentials must fail before a client is created")
    monkeypatch.setattr(httpx, "AsyncClient", unexpected_client)
    with pytest.raises(ProviderError) as caught:
        await OpenAICompatibleAdapter(api_key="").complete(REQUEST)
    assert caught.value.delivery_state.value == "not_dispatched"


def test_retry_after_accepts_seconds_and_dates_and_rejects_invalid_values() -> None:
    from datetime import datetime, timezone
    from app.providers.openai_compatible import _retry_after
    clock = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert _retry_after("12") == 12
    assert _retry_after("Thu, 01 Jan 2026 00:00:20 GMT", now=clock) == 20
    assert _retry_after("Wed, 31 Dec 2025 00:00:00 GMT", now=clock) == 0
    for value in [None, "bad", "-3", "1.5", "²", "9" * 1000]:
        assert _retry_after(value, now=clock) is None


def test_usage_contract_rejects_inconsistent_or_boolean_counts() -> None:
    from pydantic import ValidationError
    from app.providers.base import TokenUsage
    with pytest.raises(ValidationError):
        TokenUsage(input_tokens=True)
    with pytest.raises(ValidationError):
        TokenUsage(input_tokens=10, total_tokens=5)


async def test_overall_deadline_stops_a_stalled_transport(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    from app.config import settings
    monkeypatch.setattr(settings, "provider_timeout_seconds", 0.01)
    cancelled = []
    async def handler(request):
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.append(True)
            raise
    adapter = mock_provider(monkeypatch, handler)
    with pytest.raises(ProviderError) as caught:
        await asyncio.wait_for(adapter.complete(REQUEST), timeout=1.0)
    assert caught.value.code.value == "timeout"
    assert caught.value.delivery_state.value == "unknown"
    assert cancelled == [True]
