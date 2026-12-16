"""Phase 9 tests: real provider contracts, streaming, BYOK vault, Ollama, and multi-model execution."""
import json
from collections.abc import Callable

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.persistence import database
from app.persistence.models import ModelRegistryRow
from app.providers.anthropic import AnthropicAdapter
from app.providers.base import CompletionRequest, ProviderError, ProviderErrorCode
from app.providers.crypto import decrypt_secret, encrypt_secret, mask_api_key
from app.providers.gemini import GeminiAdapter
from app.providers.ollama import OllamaAdapter, validate_ollama_base_url
from app.providers.openai_compatible import OpenAICompatibleAdapter
from app.registry.models_catalog import seed_model_registry


_REAL_ASYNC_CLIENT = httpx.AsyncClient


def _patch_httpx(monkeypatch: pytest.MonkeyPatch, handler: Callable[[httpx.Request], httpx.Response]) -> None:
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: _REAL_ASYNC_CLIENT(transport=transport, **kw))


def test_groq_byok_validation_and_chat(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    key = "gsk-fake-account-key"
    config_url = "/v1/providers/configs/groq"
    saved = client.put(config_url, json={"api_key": key})
    assert saved.status_code == 200
    assert saved.json()["effective_source"] == "byok"
    assert saved.json()["default_test_model"] == "openai/gpt-oss-20b"
    assert key not in saved.text
    assert client.put(config_url, json={"base_url": "https://example.com/v1"}).status_code == 422
    assert client.post(f"{config_url}/validate", json={"base_url": "https://example.com/v1"}).status_code == 422

    def handler(req: httpx.Request) -> httpx.Response:
        assert str(req.url) == "https://api.groq.com/openai/v1/chat/completions"
        assert req.headers["authorization"] == f"Bearer {key}"
        payload = json.loads(req.content)
        assert payload["model"] in {"openai/gpt-oss-20b", "openai/gpt-oss-120b"}
        assert payload["max_completion_tokens"] > 0
        assert "max_tokens" not in payload
        if payload.get("stream"):
            return httpx.Response(
                200,
                text='data: {"choices":[{"delta":{"content":"Hello from Groq"}}]}\n\ndata: [DONE]\n\n',
                headers={"content-type": "text/event-stream"},
            )
        return httpx.Response(200, json={
            "model": payload["model"],
            "choices": [{"message": {"content": "Hello from Groq"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16},
        })

    _patch_httpx(monkeypatch, handler)
    validated = client.post(f"{config_url}/validate", json={})
    assert validated.status_code == 200
    assert validated.json()["probe"]["model_id"] == "openai/gpt-oss-20b"
    models = [model for model in client.get("/v1/models").json() if model["provider_key"] == "groq"]
    assert {model["model_id"] for model in models} == {"openai/gpt-oss-20b", "openai/gpt-oss-120b"}
    assert all(model["provider_configured"] and model["credential_source"] == "byok" for model in models)

    session_id = client.post("/v1/chat/sessions", json={}).json()["id"]
    messages_url = f"/v1/chat/sessions/{session_id}/messages"
    response = client.post(messages_url, json={"content": "Explain Python lists."})
    assert response.status_code == 200
    assistant = response.json()["assistant_message"]
    assert assistant["content"] == "Hello from Groq"
    assert (assistant["tokens_in"], assistant["tokens_out"]) == (12, 4)
    assert assistant["execution_trace"]["steps"][0]["credential_source"] == "byok"

    streamed = client.post(f"{messages_url}/stream", json={"content": "Give an example."})
    assert streamed.status_code == 200
    assert "event: delta" in streamed.text
    assert "Hello from Groq" in streamed.text
    assert "event: done" in streamed.text


def test_groq_server_provisioning_and_registry_backfill(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.registry.seed import main

    monkeypatch.setattr(settings, "provider_mode", "live")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "groq_api_key", "gsk-fake-server-key")
    monkeypatch.setattr("sys.argv", ["seed", "--all", "--add-groq"])
    with database.SessionLocal() as session:
        session.delete(session.get(ModelRegistryRow, "groq-gpt-oss-20b"))
        existing = session.get(ModelRegistryRow, "openai-gpt-4o-mini")
        existing.name = "Existing catalog override"
        session.commit()
        seed_model_registry(session)
        assert session.get(ModelRegistryRow, "groq-gpt-oss-20b") is not None
        assert existing.name == "Existing catalog override"

    main()
    main()
    models = [model for model in client.get("/v1/models").json() if model["provider_key"] == "groq"]
    assert len(models) == 2
    assert all(model["provider_configured"] and model["credential_source"] == "server" for model in models)
    candidates = client.get("/v1/labs/candidates").json()["items"]
    assert {candidate["id"] for candidate in candidates} == {"groq-gpt-oss-20b", "groq-gpt-oss-120b"}
    assert client.get("/v1/runtime/status").json()["providers"]["groq"] is True

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.host == "api.groq.com"
        assert req.headers["authorization"] == "Bearer gsk-fake-server-key"
        return httpx.Response(200, json={"choices": [{"message": {"content": "Groq server reply"}}]})

    _patch_httpx(monkeypatch, handler)
    run = client.post("/v1/runs", json={"goal": "Explain Python lists."})
    assert run.status_code == 200
    assert run.json()["status"] == "succeeded"
    assert run.json()["output"] == "Groq server reply"


# ── 1. Encryption & masking ────────────────────────────────────────────────


def test_secret_encryption_roundtrip_and_tamper_detection() -> None:
    secret = "sk-proj-supersecret-1234567890"
    encrypted_a = encrypt_secret(secret)
    encrypted_b = encrypt_secret(secret)

    assert encrypted_a.startswith("v1:")
    assert encrypted_a != encrypted_b
    assert secret not in encrypted_a
    assert decrypt_secret(encrypted_a) == secret
    assert decrypt_secret(encrypted_b) == secret

    tampered = encrypted_a[:-4] + ("AAAA" if encrypted_a[-4:] != "AAAA" else "BBBB")
    assert decrypt_secret(tampered) == ""
    assert mask_api_key(secret) == "sk-p••••7890"


# ── 2. Real adapter contracts, streaming & error safety ─────────────────────


async def test_openai_stream_and_error_classification(monkeypatch: pytest.MonkeyPatch) -> None:
    sse_body = (
        'data: {"choices":[{"delta":{"content":"Hello "}}]}\n\n'
        'data: {"choices":[{"delta":{"content":"OpenAI"}}],"usage":{"prompt_tokens":12,"completion_tokens":4}}\n\n'
        "data: [DONE]\n\n"
    )

    def ok_handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/v1/chat/completions"
        assert req.headers["authorization"] == "Bearer sk-user-openai"
        payload = json.loads(req.content)
        if payload.get("stream"):
            return httpx.Response(
                200,
                text=sse_body,
                headers={"content-type": "text/event-stream", "x-request-id": "req_oai_stream"},
            )
        return httpx.Response(
            200,
            json={
                "model": "gpt-4o-mini",
                "choices": [{"message": {"content": "Hello OpenAI"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16},
            },
            headers={"x-request-id": "req_oai_sync"},
        )

    _patch_httpx(monkeypatch, ok_handler)
    adapter = OpenAICompatibleAdapter(api_key="sk-user-openai")
    chunks = [
        chunk
        async for chunk in adapter.stream(
            CompletionRequest(prompt="Say hi", model_id="gpt-4o-mini", capability_name="Chat")
        )
    ]
    assert "".join(chunks) == "Hello OpenAI"

    completed = await adapter.complete(
        CompletionRequest(prompt="Say hi", model_id="gpt-4o-mini", capability_name="Chat")
    )
    assert completed.text == "Hello OpenAI"
    assert completed.usage.input_tokens == 12
    assert completed.usage.output_tokens == 4
    assert completed.provider_request_id == "req_oai_sync"

    for status, expected_code in [
        (401, ProviderErrorCode.AUTHENTICATION),
        (402, ProviderErrorCode.RATE_LIMIT),
        (404, ProviderErrorCode.INVALID_REQUEST),
        (429, ProviderErrorCode.RATE_LIMIT),
        (503, ProviderErrorCode.UNAVAILABLE),
    ]:
        _patch_httpx(
            monkeypatch,
            lambda req, code=status: httpx.Response(
                code,
                text="INTERNAL_UPSTREAM_STACK_SECRET",
                headers={"retry-after": "7"} if code == 429 else {},
            ),
        )
        with pytest.raises(ProviderError) as exc_info:
            await OpenAICompatibleAdapter(api_key="sk-user-openai").complete(
                CompletionRequest(prompt="Hi", model_id="gpt-4o-mini", capability_name="Chat")
            )
        assert exc_info.value.code == expected_code
        assert str(status) in str(exc_info.value)
        assert "INTERNAL_UPSTREAM_STACK_SECRET" not in str(exc_info.value)
        if status == 429:
            assert exc_info.value.retry_after_seconds == 7.0


async def test_anthropic_alias_normalization_and_streaming(monkeypatch: pytest.MonkeyPatch) -> None:
    sse_body = (
        'event: message_start\ndata: {"type":"message_start","message":{"model":"claude-sonnet-4-20250514","usage":{"input_tokens":18}}}\n\n'
        'event: content_block_delta\ndata: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Claude "}}\n\n'
        'event: content_block_delta\ndata: {"type":"content_block_delta","delta":{"type":"text_delta","text":"ready"}}\n\n'
        'event: message_delta\ndata: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":5}}\n\n'
    )
    seen_models: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/v1/messages"
        assert req.headers["x-api-key"] == "sk-ant-byok"
        body = json.loads(req.content)
        seen_models.append(body["model"])
        if body.get("stream"):
            return httpx.Response(200, text=sse_body, headers={"request-id": "req_ant_1"})
        return httpx.Response(
            200,
            json={
                "model": "claude-sonnet-4-20250514",
                "content": [{"type": "text", "text": "Claude ready"}],
                "usage": {"input_tokens": 18, "output_tokens": 5},
                "stop_reason": "end_turn",
            },
            headers={"request-id": "req_ant_2"},
        )

    _patch_httpx(monkeypatch, handler)
    adapter = AnthropicAdapter(api_key="sk-ant-byok")
    chunks = [
        c
        async for c in adapter.stream(
            CompletionRequest(
                prompt="Plan architecture",
                model_id="claude-3-5-sonnet-latest",
                capability_name="Architecture",
                system_prompt="Be concise",
            )
        )
    ]
    assert seen_models == ["claude-sonnet-4-20250514"]
    assert "".join(chunks) == "Claude ready"

    sync_res = await adapter.complete(
        CompletionRequest(
            prompt="Plan architecture",
            model_id="claude-3-5-sonnet-latest",
            capability_name="Architecture",
        )
    )
    assert sync_res.usage.input_tokens == 18
    assert sync_res.usage.output_tokens == 5
    assert sync_res.reported_model_id == "claude-sonnet-4-20250514"


async def test_gemini_streaming_and_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    sse_body = (
        'data: {"candidates":[{"content":{"parts":[{"text":"Gemini "}]}}],"modelVersion":"gemini-3.5-flash-lite"}\n\n'
        'data: {"candidates":[{"content":{"parts":[{"text":"live"}]},"finishReason":"STOP"}],"usageMetadata":{"promptTokenCount":14,"candidatesTokenCount":6}}\n\n'
    )

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.headers["x-goog-api-key"] == "gem-byok-key"
        assert req.url.path.startswith("/v1beta/models/gemini-3.5-flash-lite:")
        assert "temperature" not in json.loads(req.content)["generationConfig"]
        if ":streamGenerateContent" in req.url.path:
            assert req.url.params.get("alt") == "sse"
            return httpx.Response(200, text=sse_body)
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": "OK"}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 14, "candidatesTokenCount": 6},
            },
        )

    _patch_httpx(monkeypatch, handler)
    adapter = GeminiAdapter(api_key="gem-byok-key")
    probe = await adapter.validate_connection("gemini-2.5-flash")
    assert probe["valid"] is True
    assert probe["model_id"] == "gemini-3.5-flash-lite"

    chunks = [
        c
        async for c in adapter.stream(
            CompletionRequest(prompt="Summarize", model_id="gemini-2.5-flash", capability_name="Summary")
        )
    ]
    assert "".join(chunks) == "Gemini live"

    sync_res = await adapter.complete(
        CompletionRequest(prompt="Summarize", model_id="gemini-2.5-flash", capability_name="Summary")
    )
    assert sync_res.usage.input_tokens == 14
    assert sync_res.usage.output_tokens == 6


def test_saved_gemini_key_validates_and_streams_without_fallback(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "provider_mode", "mock")
    monkeypatch.setattr(settings, "gemini_model", "gemini-2.5-flash")
    # Simulate the registry already populated by an older version.
    with database.SessionLocal() as session:
        for registry_id, previous_name in [
            ("gemini-2.5-flash", "Gemini 2.5 Flash"),
            ("gemini-2.5-pro", "Gemini 2.5 Pro"),
        ]:
            model = session.get(ModelRegistryRow, registry_id)
            model.model_id = registry_id
            model.name = previous_name
        session.commit()
        seed_model_registry(session)
        assert session.get(ModelRegistryRow, "gemini-2.5-pro").model_id == "gemini-3.8-flash"

    key = "gem-fake-account-key"
    config_url = "/v1/providers/configs/gemini"
    saved = client.put(config_url, json={"api_key": f" {key} ", "base_url": "", "is_enabled": True})
    assert saved.status_code == 200
    assert saved.json()["effective_source"] == "byok"
    assert saved.json()["default_test_model"] == "gemini-3.5-flash-lite"
    assert key not in saved.text

    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.host == "generativelanguage.googleapis.com"
        assert req.headers["x-goog-api-key"] == key
        model, operation = req.url.path.rsplit("/", 1)[-1].split(":")
        assert model == "gemini-3.5-flash-lite"
        calls.append(operation)
        payload = json.loads(req.content)
        assert "temperature" not in payload["generationConfig"]
        if operation == "generateContent":
            assert payload["generationConfig"]["maxOutputTokens"] >= 256
            return httpx.Response(
                200, json={"candidates": [{"content": {"parts": [{"text": "OK"}]}}]},
            )
        assert req.url.params["alt"] == "sse"
        return httpx.Response(
            200,
            text='data: {"candidates":[{"content":{"parts":[{"text":"Gemini account reply."}]}}]}\n\n',
        )

    _patch_httpx(monkeypatch, handler)
    validated = client.post(f"{config_url}/validate", json={})
    assert validated.status_code == 200
    assert validated.json()["probe"]["model_id"] == "gemini-3.5-flash-lite"

    session_id = client.post("/v1/chat/sessions", json={}).json()["id"]
    response = client.post(
        f"/v1/chat/sessions/{session_id}/messages/stream",
        json={"content": "Summarize this short sentence.", "preference": "speed"},
    )
    assert response.status_code == 200
    assert "event: done" in response.text
    turn = next(
        json.loads(line[6:]) for line in response.text.splitlines()
        if line.startswith("data: ") and '"assistant_message"' in line
    )
    assistant = turn["assistant_message"]
    assert assistant["content"] == "Gemini account reply."
    assert assistant["routing_decision"]["fallback_used"] is False
    step = assistant["execution_trace"]["steps"][0]
    assert step["credential_source"] == "byok"
    assert step["provider_key"] == "gemini"
    assert calls == ["generateContent", "streamGenerateContent"]


async def test_ollama_discovery_completion_and_streaming(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError):
        validate_ollama_base_url("http://169.254.169.254/latest")
    with pytest.raises(ValueError):
        validate_ollama_base_url("ftp://localhost:11434")

    ndjson_stream = (
        '{"model":"llama3.2:3b","message":{"content":"Local "},"done":false}\n'
        '{"model":"llama3.2:3b","message":{"content":"Ollama"},"done":true,"prompt_eval_count":9,"eval_count":3,"done_reason":"stop"}\n'
    )

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": "llama3.2:3b",
                            "size": 2000000000,
                            "details": {"parameter_size": "3B", "family": "llama"},
                        }
                    ]
                },
            )
        payload = json.loads(req.content)
        if payload.get("stream"):
            return httpx.Response(200, text=ndjson_stream)
        return httpx.Response(
            200,
            json={
                "model": "llama3.2:3b",
                "message": {"content": "Local answer"},
                "done_reason": "stop",
                "prompt_eval_count": 11,
                "eval_count": 4,
            },
        )

    _patch_httpx(monkeypatch, handler)
    adapter = OllamaAdapter(base_url="http://127.0.0.1:11434")
    discovered = await adapter.list_local_models()
    assert discovered[0]["name"] == "llama3.2:3b"
    assert discovered[0]["parameter_size"] == "3B"

    res = await adapter.complete(CompletionRequest(prompt="Hi", model_id="llama3.2:3b", capability_name="Chat"))
    assert res.text == "Local answer"
    assert res.usage.input_tokens == 11
    assert res.usage.output_tokens == 4
    assert res.is_mock is False

    chunks = [
        c
        async for c in adapter.stream(CompletionRequest(prompt="Hi", model_id="llama3.2:3b", capability_name="Chat"))
    ]
    assert "".join(chunks) == "Local Ollama"


# ── 3. BYOK Vault, Validation, Isolation & Model Discovery API ──────────────


def test_byok_crud_validation_security_and_isolation(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    secret_key = "sk-proj-user-a-secret-98765"
    put_res = client.put(
        "/v1/providers/configs/openai_compatible",
        json={"api_key": secret_key, "is_enabled": True},
    )
    assert put_res.status_code == 200
    body = put_res.json()
    assert body["has_byok_key"] is True
    assert body["key_hint"] == "sk-p••••8765"
    assert body["effective_source"] == "byok"
    assert secret_key not in put_res.text

    list_res = client.get("/v1/providers/configs")
    assert list_res.status_code == 200
    assert secret_key not in list_res.text

    # Validation success -> validated
    _patch_httpx(
        monkeypatch,
        lambda req: httpx.Response(
            200,
            json={"choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 3, "completion_tokens": 1}},
        ),
    )
    val_ok = client.post("/v1/providers/configs/openai_compatible/validate", json={})
    assert val_ok.status_code == 200
    assert val_ok.json()["valid"] is True
    assert val_ok.json()["config"]["validation_status"] == "validated"

    # Validation failure -> failed + 502 without leaking body
    _patch_httpx(
        monkeypatch,
        lambda req: httpx.Response(401, text="SECRET_KEY_FAILURE_BODY"),
    )
    val_fail = client.post("/v1/providers/configs/openai_compatible/validate", json={})
    assert val_fail.status_code == 502
    assert "SECRET_KEY_FAILURE_BODY" not in val_fail.text
    configs_after = {item["provider_key"]: item for item in client.get("/v1/providers/configs").json()["providers"]}
    assert configs_after["openai_compatible"]["validation_status"] == "failed"

    # Delete removes user BYOK credential cleanly
    del_res = client.delete(
        "/v1/providers/configs/openai_compatible",
        headers={"Content-Type": "application/json"},
    )
    assert del_res.status_code == 204
    configs_deleted = {item["provider_key"]: item for item in client.get("/v1/providers/configs").json()["providers"]}
    assert configs_deleted["openai_compatible"]["has_byok_key"] is False

    # Re-save for cross-user isolation check
    assert client.put("/v1/providers/configs/openai_compatible", json={"api_key": secret_key, "is_enabled": True}).status_code == 200

    # SSRF / metadata URL blocked cleanly
    bad_url = client.put(
        "/v1/providers/configs/ollama",
        json={"base_url": "http://169.254.169.254", "is_enabled": True},
    )
    assert bad_url.status_code == 422

    # User B cannot view User A's BYOK key
    client_b_signup = client.post("/v1/auth/signup", json={"email": "userb@example.com", "password": "userb-password-123"})
    assert client_b_signup.status_code == 201
    b_configs = {item["provider_key"]: item for item in client.get("/v1/providers/configs").json()["providers"]}
    assert b_configs["openai_compatible"]["has_byok_key"] is False
    assert b_configs["openai_compatible"]["effective_source"] == "mock"


def test_ollama_discovery_endpoint_exposes_models_in_registry(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_httpx(
        monkeypatch,
        lambda req: httpx.Response(
            200,
            json={"models": [{"name": "qwen2.5-coder:7b", "size": 4500000000, "details": {"parameter_size": "7B", "family": "qwen2"}}]},
        ),
    )
    disc = client.get("/v1/providers/ollama/models")
    assert disc.status_code == 200
    assert disc.json()["models"][0]["name"] == "qwen2.5-coder:7b"

    saved = client.put(
        "/v1/providers/configs/ollama",
        json={
            "base_url": "http://127.0.0.1:11434",
            "custom_models": [{"model_id": "qwen2.5-coder:7b", "name": "Qwen 2.5 Coder 7B"}],
            "is_enabled": True,
        },
    )
    assert saved.status_code == 200

    models_res = client.get("/v1/models")
    assert models_res.status_code == 200
    by_id = {m["id"]: m for m in models_res.json()}
    assert "ollama:qwen2.5-coder:7b" in by_id
    assert by_id["ollama:qwen2.5-coder:7b"]["credential_source"] == "local"
    assert by_id["ollama:qwen2.5-coder:7b"]["provider_configured"] is True


# ── 4. Real Live Chat Streaming & Multi-Provider Workflow (Mock server + BYOK/Ollama) ──


def test_live_byok_chat_streaming_and_non_mock_accounting(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Enable BYOK for all 3 cloud providers on the test user so routing hits real HTTP even in mock server mode
    for key, val in [
        ("openai_compatible", "sk-live-openai"),
        ("anthropic", "sk-live-ant"),
        ("gemini", "gem-live-key"),
    ]:
        assert client.put(f"/v1/providers/configs/{key}", json={"api_key": val, "is_enabled": True}).status_code == 200

    def multi_handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.openai.com":
            payload = json.loads(req.content)
            if payload.get("stream"):
                return httpx.Response(
                    200,
                    text=(
                        'data: {"choices":[{"delta":{"content":"Genuine "}}]}\n\n'
                        'data: {"choices":[{"delta":{"content":"GPT response."}}],"usage":{"prompt_tokens":20,"completion_tokens":8}}\n\n'
                        "data: [DONE]\n\n"
                    ),
                )
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": "Genuine GPT sync response."}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 20, "completion_tokens": 8},
                },
            )
        if req.url.host == "api.anthropic.com":
            payload = json.loads(req.content)
            if payload.get("stream"):
                return httpx.Response(
                    200,
                    text=(
                        'event: message_start\ndata: {"type":"message_start","message":{"model":"claude-sonnet-4-20250514","usage":{"input_tokens":22}}}\n\n'
                        'event: content_block_delta\ndata: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Genuine Claude response."}}\n\n'
                        'event: message_delta\ndata: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":9}}\n\n'
                    ),
                )
            return httpx.Response(
                200,
                json={
                    "model": "claude-sonnet-4-20250514",
                    "content": [{"type": "text", "text": "Genuine Claude sync response."}],
                    "usage": {"input_tokens": 22, "output_tokens": 9},
                },
            )
        if ":streamGenerateContent" in req.url.path:
            return httpx.Response(
                200,
                text=(
                    'data: {"candidates":[{"content":{"parts":[{"text":"Genuine Gemini response."}]},"finishReason":"STOP"}],"usageMetadata":{"promptTokenCount":19,"candidatesTokenCount":7}}\n\n'
                ),
            )
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": "Genuine Gemini sync response."}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 19, "candidatesTokenCount": 7},
            },
        )

    _patch_httpx(monkeypatch, multi_handler)

    session = client.post("/v1/chat/sessions", json={"default_preference": "speed"}).json()
    with client.stream(
        "POST",
        f"/v1/chat/sessions/{session['id']}/messages/stream",
        json={"content": "Explain Python list comprehensions", "preference": "speed"},
    ) as resp:
        assert resp.status_code == 200
        raw_sse = resp.read().decode("utf-8")

    assert "event: user_saved" in raw_sse
    assert "event: step_start" in raw_sse
    assert "event: delta" in raw_sse
    assert "event: done" in raw_sse

    done_line = [
        line[6:]
        for line in raw_sse.splitlines()
        if line.startswith("data: ") and '"assistant_message"' in line
    ][-1]
    turn = json.loads(done_line)
    assistant = turn["assistant_message"]
    assert "Genuine " in assistant["content"]
    assert assistant["execution_trace"]["is_mock"] is False
    assert assistant["execution_trace"]["steps"][0]["is_mock"] is False
    assert assistant["execution_trace"]["steps"][0]["credential_source"] == "byok"

    # Follow-up non-streaming turn captures exact token usage from provider
    sync_turn = client.post(
        f"/v1/chat/sessions/{session['id']}/messages",
        json={"content": "Give one concise example", "preference": "speed"},
    ).json()
    sync_assistant = sync_turn["assistant_message"]
    assert sync_assistant["execution_trace"]["is_mock"] is False
    assert sync_assistant["tokens_in"] is not None and sync_assistant["tokens_in"] > 0
    assert sync_assistant["tokens_out"] is not None and sync_assistant["tokens_out"] > 0


def test_developer_workflow_executes_mixed_byok_and_local_ollama_pipeline(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert client.put("/v1/providers/configs/openai_compatible", json={"api_key": "sk-oai-wf", "is_enabled": True}).status_code == 200
    assert client.put(
        "/v1/providers/configs/ollama",
        json={
            "base_url": "http://127.0.0.1:11434",
            "custom_models": [{"model_id": "llama3.2:3b", "name": "Llama 3.2 3B"}],
            "is_enabled": True,
        },
    ).status_code == 200

    called_backends: list[str] = []

    def pipeline_handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.openai.com":
            called_backends.append("openai")
            payload = json.loads(req.content)
            assert "Build AI Mohalla docs" in payload["messages"][-1]["content"]
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": "Research findings from OpenAI"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 30, "completion_tokens": 12},
                },
            )
        if req.url.host == "127.0.0.1" and req.url.path == "/api/chat":
            called_backends.append("ollama")
            payload = json.loads(req.content)
            assert "Research findings from OpenAI" in payload["messages"][-1]["content"]
            return httpx.Response(
                200,
                json={
                    "model": "llama3.2:3b",
                    "message": {"content": "Local synthesis from Ollama"},
                    "done_reason": "stop",
                    "prompt_eval_count": 25,
                    "eval_count": 10,
                },
            )
        raise AssertionError(f"Unexpected upstream request: {req.url}")

    _patch_httpx(monkeypatch, pipeline_handler)

    graph = {
        "nodes": [
            {"node_key": "input", "node_type": "input", "name": "Task Input"},
            {
                "node_key": "cloud_researcher",
                "node_type": "ai_agent",
                "name": "Cloud Researcher",
                "config": {
                    "role": "Researcher",
                    "model_registry_id": "openai-gpt-4o-mini",
                    "prompt_template": "Research: {{input.prompt}}",
                },
            },
            {
                "node_key": "local_writer",
                "node_type": "ai_agent",
                "name": "Local Writer",
                "config": {
                    "role": "Content Writer",
                    "model_registry_id": "ollama:llama3.2:3b",
                    "prompt_template": "Summarize locally: {{cloud_researcher.output}}",
                },
            },
            {
                "node_key": "output",
                "node_type": "output",
                "name": "Final Output",
                "config": {"output_template": "{{local_writer.output}}"},
            },
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "cloud_researcher"},
            {"edge_key": "e2", "source_node_key": "cloud_researcher", "target_node_key": "local_writer"},
            {"edge_key": "e3", "source_node_key": "local_writer", "target_node_key": "output"},
        ],
    }

    wf = client.post("/v1/workflows", json={"name": "Hybrid Cloud + Ollama", "graph": graph}).json()
    ex = client.post(
        f"/v1/workflows/{wf['id']}/execute",
        json={"input_payload": {"prompt": "Build AI Mohalla docs"}, "run_async": False},
    ).json()

    assert ex["status"] == "completed"
    assert called_backends == ["openai", "ollama"]
    assert ex["output_payload"]["output"] == "Local synthesis from Ollama"
    by_node = {n["node_key"]: n for n in ex["node_executions"]}
    assert by_node["cloud_researcher"]["output_data"]["is_mock"] is False
    assert by_node["cloud_researcher"]["tokens_in"] == 30
    assert by_node["local_writer"]["output_data"]["is_mock"] is False
    assert by_node["local_writer"]["tokens_out"] == 10
