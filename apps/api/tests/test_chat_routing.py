import json
import httpx
import pytest
from fastapi.testclient import TestClient

from app.domain.models import ComplexityLevel, Preference, TaskType
from app.orchestration.select import route_models
from app.orchestration.understand import understand_task
from app.persistence import database as persistence
from app.providers.base import CompletionRequest, CompletionResult, DeliveryState, ProviderError, ProviderErrorCode
from app.providers.gemini import GeminiAdapter
from app.registry.models_catalog import default_model_registry


@pytest.mark.parametrize(
    "prompt,expected_type,expected_complexity",
    [
        ("What is gradient descent?", TaskType.EXPLAIN, ComplexityLevel.SIMPLE),
        ("Summarize this article into key takeaways.", TaskType.SUMMARIZE, ComplexityLevel.SIMPLE),
        ("Write a Python function to parse CSV files cleanly.", TaskType.CODE, ComplexityLevel.SIMPLE),
        ("Draft a launch email for our new developer product.", TaskType.WRITING, ComplexityLevel.SIMPLE),
        ("Analyze the trade-offs and risks in this SQL query.", TaskType.ANALYSIS, ComplexityLevel.SIMPLE),
        (
            "Research how to build a marriage portal and provide a complete technical implementation plan.",
            TaskType.RESEARCH,
            ComplexityLevel.COMPLEX,
        ),
        (
            "Architect a scalable microservice database schema and technical specification for payments.",
            TaskType.ARCHITECTURE,
            ComplexityLevel.COMPLEX,
        ),
        ("Hello there", TaskType.OTHER, ComplexityLevel.SIMPLE),
    ],
)
def test_task_classification_and_complexity(prompt: str, expected_type: TaskType, expected_complexity: ComplexityLevel) -> None:
    understanding = understand_task(prompt)
    assert understanding.task_type == expected_type
    assert understanding.complexity == expected_complexity


def test_routing_preferences_select_distinct_specialized_models() -> None:
    models = default_model_registry()

    research_quality = route_models(models, Preference.QUALITY, understand_task("Research startup competitors"))
    research_speed = route_models(models, Preference.SPEED, understand_task("Research startup competitors"))
    research_cost = route_models(models, Preference.COST, understand_task("Research startup competitors"))
    code_quality = route_models(models, Preference.QUALITY, understand_task("Implement an async worker in Python"))
    summarize_balanced = route_models(models, Preference.BALANCED, understand_task("Summarize these meeting notes"))

    assert research_quality.selected_model_registry_id == "gemini-2.5-pro"
    assert research_speed.selected_model_registry_id == "gemini-2.5-flash"
    assert research_cost.selected_model_registry_id == "gemini-2.5-flash"
    assert code_quality.selected_model_registry_id in {"anthropic-claude-sonnet", "openai-gpt-4o", "groq-gpt-oss-120b"}
    assert summarize_balanced.selected_model_registry_id in {"gemini-2.5-flash", "openai-gpt-4o-mini"}
    assert len(research_quality.ranked_model_ids) == len(models)


def test_models_endpoint_returns_registry_without_secrets(client: TestClient) -> None:
    response = client.get("/v1/models")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    models = response.json()
    assert len(models) >= 6
    ids = {m["id"] for m in models}
    assert {"openai-gpt-4o-mini", "openai-gpt-4o", "anthropic-claude-sonnet", "gemini-2.5-flash", "gemini-2.5-pro"}.issubset(ids)
    assert "api_key" not in response.text


def test_chat_session_lifecycle_and_multi_turn_persistence(client: TestClient) -> None:
    create_res = client.post("/v1/chat/sessions", json={"default_preference": "balanced"})
    assert create_res.status_code == 201
    session_id = create_res.json()["id"]

    turn1 = client.post(
        f"/v1/chat/sessions/{session_id}/messages",
        json={"content": "Explain how consistent hashing works.", "preference": "speed"},
    )
    assert turn1.status_code == 200
    data1 = turn1.json()
    assert data1["assistant_message"]["status"] == "succeeded"
    assert data1["assistant_message"]["routing_decision"]["task_type"] == "explain"
    assert data1["assistant_message"]["routing_decision"]["strategy"] == "single_step"
    assert data1["assistant_message"]["execution_trace"]["is_mock"] is True
    assert "Explain how consistent hashing works" in data1["session"]["title"]

    turn2 = client.post(
        f"/v1/chat/sessions/{session_id}/messages",
        json={"content": "Summarize that into three takeaways.", "preference": "cost"},
    )
    assert turn2.status_code == 200
    assert turn2.json()["assistant_message"]["routing_decision"]["task_type"] == "summarize"

    detail = client.get(f"/v1/chat/sessions/{session_id}")
    assert detail.status_code == 200
    assert len(detail.json()["messages"]) == 4

    # Owner isolation check
    client.post("/v1/auth/signup", json={"email": "other-chat@example.com", "password": "long-unique-password"})
    assert client.get(f"/v1/chat/sessions/{session_id}").status_code == 404
    assert client.get("/v1/chat/sessions").json() == []


def test_complex_multi_step_orchestration_passes_outputs_between_steps(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    recorded_prompts: list[tuple[str, str]] = []

    class CapturingAdapter:
        key = "capturing"

        async def complete(self, request: CompletionRequest) -> CompletionResult:
            recorded_prompts.append((request.capability_name, request.prompt))
            step_marker = f"OUTPUT_FROM_{request.capability_name.upper().replace(' ', '_')}"
            return CompletionResult(
                text=f"{step_marker}: Completed analysis for step.",
                is_mock=True,
            )

    monkeypatch.setattr("app.orchestration.chat_pipeline.get_adapter", lambda provider_key: CapturingAdapter())

    session_id = client.post("/v1/chat/sessions", json={}).json()["id"]
    res = client.post(
        f"/v1/chat/sessions/{session_id}/messages",
        json={
            "content": "Research how to build a marriage portal and provide a complete technical implementation plan.",
            "preference": "quality",
        },
    )
    assert res.status_code == 200
    assistant = res.json()["assistant_message"]
    assert assistant["status"] == "succeeded"
    assert assistant["routing_decision"]["complexity"] == "complex"
    assert assistant["routing_decision"]["strategy"] == "multi_step"

    steps = assistant["execution_trace"]["steps"]
    assert len(steps) == 3
    assert len(recorded_prompts) == 3

    # Step 2 must receive Step 1's output; Step 3 must receive both Step 1 and Step 2 outputs.
    step1_marker = f"OUTPUT_FROM_{steps[0]['selected_model_name'].upper().replace(' ', '_')}"
    step2_marker = f"OUTPUT_FROM_{steps[1]['selected_model_name'].upper().replace(' ', '_')}"
    assert step1_marker in recorded_prompts[1][1]
    assert step1_marker in recorded_prompts[2][1]
    assert step2_marker in recorded_prompts[2][1]


def test_provider_failure_triggers_fallback_to_next_ranked_model(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts: list[str] = []

    class FlakyAdapter:
        def __init__(self, provider_key: str) -> None:
            self.key = provider_key

        async def complete(self, request: CompletionRequest) -> CompletionResult:
            attempts.append(self.key)
            if len(attempts) == 1:
                raise ProviderError(
                    "Rate limit exceeded",
                    code=ProviderErrorCode.RATE_LIMIT,
                    delivery_state=DeliveryState.RESPONSE_RECEIVED,
                )
            return CompletionResult(text="Recovered via fallback model.", is_mock=True)

    monkeypatch.setattr("app.orchestration.chat_pipeline.get_adapter", lambda key: FlakyAdapter(key))

    session_id = client.post("/v1/chat/sessions", json={}).json()["id"]
    res = client.post(
        f"/v1/chat/sessions/{session_id}/messages",
        json={"content": "Explain Raft consensus.", "preference": "quality"},
    )
    assert res.status_code == 200
    msg = res.json()["assistant_message"]
    assert msg["status"] == "succeeded"
    assert msg["content"] == "Recovered via fallback model."
    assert msg["routing_decision"]["fallback_used"] is True
    step = msg["execution_trace"]["steps"][0]
    assert step["fallback_used"] is True
    assert step["fallback_from"] is not None
    assert "Rate limit exceeded" in step["primary_error"]
    assert len(attempts) == 2


def test_all_providers_failing_saves_failed_chat_message(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class DownAdapter:
        key = "down"

        async def complete(self, request: CompletionRequest) -> CompletionResult:
            raise ProviderError("Provider unavailable", code=ProviderErrorCode.UNAVAILABLE)

    monkeypatch.setattr("app.orchestration.chat_pipeline.get_adapter", lambda key: DownAdapter())

    session_id = client.post("/v1/chat/sessions", json={}).json()["id"]
    res = client.post(
        f"/v1/chat/sessions/{session_id}/messages",
        json={"content": "Explain CAP theorem.", "preference": "balanced"},
    )
    assert res.status_code == 200
    msg = res.json()["assistant_message"]
    assert msg["status"] == "failed"
    assert "unavailable" in msg["error"].lower()


async def test_gemini_adapter_contract_and_error_safety(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == "gem-test-key"
        assert request.url.path == "/v1beta/models/gemini-3.8-flash:generateContent"
        body = json.loads(request.content)
        assert body["systemInstruction"]["parts"][0]["text"] == "Be concise"
        assert "temperature" not in body["generationConfig"]
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": "Gemini reply"}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 8, "totalTokenCount": 20},
                "modelVersion": "gemini-3.8-flash",
            },
            headers={"x-goog-request-id": "gem-req-1"},
        )

    client_class = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: client_class(transport=httpx.MockTransport(handler), **kwargs),
    )
    adapter = GeminiAdapter(api_key="gem-test-key")
    result = await adapter.complete(
        CompletionRequest(
            prompt="Hi",
            model_id="gemini-2.5-pro",
            capability_name="Gemini 3.8 Flash",
            system_prompt="Be concise",
        )
    )
    assert result.text == "Gemini reply"
    assert result.usage.input_tokens == 12
    assert result.usage.output_tokens == 8
    assert result.usage.total_tokens == 20
    assert result.provider_request_id == "gem-req-1"
    assert result.reported_model_id == "gemini-3.8-flash"


def test_all_four_preferences_and_session_management_end_to_end(client: TestClient) -> None:
    session_id = client.post("/v1/chat/sessions", json={"title": "Routing Preferences"}).json()["id"]

    chosen_by_pref: dict[str, str] = {}
    for pref in ("balanced", "quality", "speed", "cost"):
        res = client.post(
            f"/v1/chat/sessions/{session_id}/messages",
            json={"content": "Research competitor positioning in AI developer tools.", "preference": pref},
        )
        assert res.status_code == 200
        assistant = res.json()["assistant_message"]
        assert assistant["status"] == "succeeded"
        chosen_by_pref[pref] = assistant["routing_decision"]["primary_model"]

    assert chosen_by_pref["quality"] == "Gemini 3.8 Flash"
    assert chosen_by_pref["speed"] == "Gemini 3.5 Flash-Lite"
    assert chosen_by_pref["cost"] == "Gemini 3.5 Flash-Lite"

    patched = client.patch(
        f"/v1/chat/sessions/{session_id}",
        json={"title": "Renamed Session", "default_preference": "quality"},
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "Renamed Session"
    assert patched.json()["default_preference"] == "quality"

    usage = client.get("/v1/usage/summary").json()
    assert len(usage["recent_usage"]) >= 4

    assert (
        client.delete(
            f"/v1/chat/sessions/{session_id}",
            headers={"Content-Type": "application/json"},
        ).status_code
        == 204
    )
    assert client.get(f"/v1/chat/sessions/{session_id}").status_code == 404
