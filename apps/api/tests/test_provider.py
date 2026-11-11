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
