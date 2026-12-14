import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.persistence import database as persistence
from app.persistence.models import UsageRecordRow
from app.providers.base import CompletionRequest, CompletionResult, DeliveryState, ProviderError, ProviderErrorCode
from app.workflows.schemas import WorkflowGraph
from app.workflows.validator import validate_workflow_graph


def _simple_graph(prompt_template: str = "Analyze: {{input.prompt}}") -> dict:
    return {
        "nodes": [
            {"node_key": "input", "node_type": "input", "name": "Input", "config": {"default_prompt": "Hello"}},
            {
                "node_key": "agent1",
                "node_type": "ai_agent",
                "name": "Analyst",
                "config": {
                    "role": "Analyst",
                    "model_registry_id": "openai-gpt-4o-mini",
                    "temperature": 0.2,
                    "max_output_tokens": 512,
                    "max_retries": 1,
                    "prompt_template": prompt_template,
                },
            },
            {
                "node_key": "output",
                "node_type": "output",
                "name": "Output",
                "config": {"output_template": "Final: {{agent1.output}}"},
            },
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "agent1"},
            {"edge_key": "e2", "source_node_key": "agent1", "target_node_key": "output"},
        ],
    }


def test_graph_validation_catches_invalid_structures() -> None:
    # Missing input & output
    res = validate_workflow_graph(WorkflowGraph.model_validate({"nodes": [], "edges": []}))
    assert not res.valid

    # Unguarded cycle without Conditional/Router
    cyclic = WorkflowGraph.model_validate(
        {
            "nodes": [
                {"node_key": "input", "node_type": "input", "name": "In"},
                {"node_key": "a", "node_type": "ai_agent", "name": "A", "config": {"role": "Dev"}},
                {"node_key": "b", "node_type": "ai_agent", "name": "B", "config": {"role": "Rev"}},
                {"node_key": "output", "node_type": "output", "name": "Out"},
            ],
            "edges": [
                {"edge_key": "e1", "source_node_key": "input", "target_node_key": "a"},
                {"edge_key": "e2", "source_node_key": "a", "target_node_key": "b"},
                {"edge_key": "e3", "source_node_key": "b", "target_node_key": "a"},
                {"edge_key": "e4", "source_node_key": "b", "target_node_key": "output"},
            ],
        }
    )
    res_cyclic = validate_workflow_graph(cyclic)
    assert not res_cyclic.valid
    assert any("Unguarded cycle" in issue.message for issue in res_cyclic.issues)

    # Unknown edge target + missing role
    bad_ref = WorkflowGraph.model_validate(
        {
            "nodes": [
                {"node_key": "input", "node_type": "input", "name": "In"},
                {"node_key": "a", "node_type": "ai_agent", "name": "A", "config": {"role": "", "prompt_template": "{{ghost.output}}"}},
                {"node_key": "output", "node_type": "output", "name": "Out"},
            ],
            "edges": [
                {"edge_key": "e1", "source_node_key": "input", "target_node_key": "missing"},
            ],
        }
    )
    res_bad = validate_workflow_graph(bad_ref)
    assert not res_bad.valid
    assert len(res_bad.issues) >= 3


def test_workflow_crud_versioning_duplicate_and_isolation(client: TestClient) -> None:
    created = client.post(
        "/v1/workflows",
        json={"name": "My Pipeline", "description": "Initial", "graph": _simple_graph()},
    )
    assert created.status_code == 201
    wf = created.json()
    assert wf["version_number"] == 1
    assert wf["validation"]["estimated_credits"] >= 1

    updated = client.put(
        f"/v1/workflows/{wf['id']}",
        json={"name": "My Pipeline v2", "description": "Updated", "graph": _simple_graph("Updated: {{input.prompt}}")},
    )
    assert updated.status_code == 200
    assert updated.json()["version_number"] == 2
    assert len(updated.json()["versions"]) == 2

    dup = client.post(f"/v1/workflows/{wf['id']}/duplicate", json={})
    assert dup.status_code == 201
    assert dup.json()["name"] == "My Pipeline v2 (Copy)"
    assert dup.json()["id"] != wf["id"]

    # Owner isolation check
    client.post("/v1/auth/signup", json={"email": "wf-other@example.com", "password": "long-unique-password"})
    assert client.get(f"/v1/workflows/{wf['id']}").status_code == 404
    assert client.get("/v1/workflows").json() == []


def test_marriage_portal_template_import_and_feedback_loop_execution(client: TestClient) -> None:
    templates = client.get("/v1/workflows/templates").json()
    assert any(t["template_slug"] == "marriage-portal" for t in templates)

    imported = client.post("/v1/workflows/templates/marriage-portal/import", json={})
    assert imported.status_code == 201
    wf_id = imported.json()["id"]

    exec_res = client.post(
        f"/v1/workflows/{wf_id}/execute",
        json={"input_payload": {"prompt": "Build a marriage portal with verified profiles."}, "run_async": False},
    )
    assert exec_res.status_code == 202
    ex = exec_res.json()
    assert ex["status"] == "completed"
    assert ex["output_payload"]["output"]

    # Verify feedback loop: developer, reviewer, and conditional must each have 2 iterations!
    dev_runs = [n for n in ex["node_executions"] if n["node_key"] == "developer"]
    rev_runs = [n for n in ex["node_executions"] if n["node_key"] == "reviewer"]
    cond_runs = [n for n in ex["node_executions"] if n["node_key"] == "conditional"]
    assert len(dev_runs) == 2
    assert len(rev_runs) == 2
    assert len(cond_runs) == 2

    assert rev_runs[0]["output_data"]["status"] == "rejected"
    assert cond_runs[0]["output_data"]["branch"] == "false"
    assert "rate limiting" in dev_runs[1]["input_data"]["reviewer"]["output"].lower()
    assert rev_runs[1]["output_data"]["status"] == "approved"
    assert cond_runs[1]["output_data"]["branch"] == "true"

    # Execution history list
    history = client.get(f"/v1/workflows/{wf_id}/executions").json()
    assert len(history) == 1
    assert history[0]["id"] == ex["id"]


def test_max_iterations_enforcement_fails_when_never_approved(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class AlwaysRejectReviewer:
        key = "mock"

        async def complete(self, request: CompletionRequest) -> CompletionResult:
            if "reviewer" in (request.system_prompt or "").lower():
                return CompletionResult(text='{"status": "rejected", "feedback": "Still incomplete"}', is_mock=True)
            return CompletionResult(text="Draft artifact", is_mock=True)

    monkeypatch.setattr("app.workflows.engine.get_adapter", lambda key: AlwaysRejectReviewer())

    imported = client.post("/v1/workflows/templates/marriage-portal/import", json={}).json()
    ex = client.post(
        f"/v1/workflows/{imported['id']}/execute",
        json={"input_payload": {"prompt": "Build portal"}, "run_async": False},
    ).json()
    assert ex["status"] == "failed"
    assert "exceeded maximum feedback iterations" in ex["error"]


def test_human_approval_pause_and_resume_with_branching(client: TestClient) -> None:
    graph = {
        "nodes": [
            {"node_key": "input", "node_type": "input", "name": "Input"},
            {"node_key": "writer", "node_type": "ai_agent", "name": "Writer", "config": {"role": "Content Writer"}},
            {"node_key": "gate", "node_type": "human_approval", "name": "Editor Review"},
            {"node_key": "out_ok", "node_type": "output", "name": "Published", "config": {"output_template": "Approved: {{gate.feedback}} :: {{writer.output}}"}},
            {"node_key": "out_no", "node_type": "output", "name": "Rejected", "config": {"output_template": "Rejected: {{gate.feedback}}"}},
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "writer"},
            {"edge_key": "e2", "source_node_key": "writer", "target_node_key": "gate"},
            {"edge_key": "e3", "source_node_key": "gate", "target_node_key": "out_ok", "source_handle": "true", "label": "approved"},
            {"edge_key": "e4", "source_node_key": "gate", "target_node_key": "out_no", "source_handle": "false", "label": "rejected"},
        ],
    }
    wf_id = client.post("/v1/workflows", json={"name": "Approval Flow", "graph": graph}).json()["id"]
    paused = client.post(f"/v1/workflows/{wf_id}/execute", json={"input_payload": {"prompt": "Write release notes"}, "run_async": False}).json()
    assert paused["status"] == "waiting_for_approval"
    assert paused["paused_node_key"] == "gate"

    resumed = client.post(
        f"/v1/workflow-executions/{paused['id']}/approve",
        json={"decision": "approved", "feedback": "Ship it!", "run_async": False},
    ).json()
    assert resumed["status"] == "completed"
    assert "Ship it!" in resumed["output_payload"]["output"]
    by_key = {n["node_key"]: n for n in resumed["node_executions"]}
    assert by_key["out_ok"]["status"] == "completed"
    assert by_key["out_no"]["status"] == "skipped"


def test_router_tools_and_utility_nodes(client: TestClient) -> None:
    graph = {
        "nodes": [
            {"node_key": "input", "node_type": "input", "name": "Input"},
            {"node_key": "calc", "node_type": "tool", "name": "Calc", "config": {"tool_name": "calculator", "tool_input": "{{input.prompt}}"}},
            {
                "node_key": "router",
                "node_type": "router",
                "name": "Value Router",
                "config": {
                    "routes": [
                        {"field": "calc.value", "operator": "gt", "value": 10, "handle": "high"},
                        {"field": "calc.value", "operator": "lte", "value": 10, "handle": "low"},
                    ]
                },
            },
            {"node_key": "util_high", "node_type": "utility", "name": "Format High", "config": {"operation": "format_template", "template": "HIGH={{calc.value}}"}},
            {"node_key": "util_low", "node_type": "utility", "name": "Format Low", "config": {"operation": "format_template", "template": "LOW={{calc.value}}"}},
            {"node_key": "output", "node_type": "output", "name": "Result"},
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "calc"},
            {"edge_key": "e2", "source_node_key": "calc", "target_node_key": "router"},
            {"edge_key": "e3", "source_node_key": "router", "target_node_key": "util_high", "source_handle": "high"},
            {"edge_key": "e4", "source_node_key": "router", "target_node_key": "util_low", "source_handle": "low"},
            {"edge_key": "e5", "source_node_key": "util_high", "target_node_key": "output"},
            {"edge_key": "e6", "source_node_key": "util_low", "target_node_key": "output"},
        ],
    }
    wf_id = client.post("/v1/workflows", json={"name": "Tool Router", "graph": graph}).json()["id"]
    ex = client.post(f"/v1/workflows/{wf_id}/execute", json={"input_payload": {"prompt": "6 * 7"}, "run_async": False}).json()
    assert ex["status"] == "completed"
    assert "HIGH=42.0" in ex["output_payload"]["output"]
    by_key = {n["node_key"]: n for n in ex["node_executions"]}
    assert by_key["util_low"]["status"] == "skipped"


def test_retries_do_not_double_bill_and_timeout_fails_safely(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts = 0

    class FlakyThenSuccessAdapter:
        key = "openai_compatible"

        async def complete(self, request: CompletionRequest) -> CompletionResult:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise ProviderError("Temporary error", code=ProviderErrorCode.UNAVAILABLE)
            return CompletionResult(text="Succeeded on retry", is_mock=True)

    monkeypatch.setattr("app.workflows.engine.get_adapter", lambda key: FlakyThenSuccessAdapter())
    wf_id = client.post("/v1/workflows", json={"name": "Retry Flow", "graph": _simple_graph()}).json()["id"]
    ex = client.post(f"/v1/workflows/{wf_id}/execute", json={"input_payload": {"prompt": "Hi"}, "run_async": False}).json()
    assert ex["status"] == "completed"
    agent_exec = next(n for n in ex["node_executions"] if n["node_key"] == "agent1")
    assert agent_exec["retry_count"] == 1
    assert attempts == 2

    with persistence.SessionLocal() as db:
        usage_rows = db.scalars(
            select(UsageRecordRow).where(
                UsageRecordRow.source_type == "workflow_node",
                UsageRecordRow.source_id == agent_exec["id"],
            )
        ).all()
        assert len(usage_rows) == 1

    # Now test timeout failure
    class SlowAdapter:
        key = "openai_compatible"

        async def complete(self, request: CompletionRequest) -> CompletionResult:
            await asyncio.sleep(0.2)
            return CompletionResult(text="Too late", is_mock=True)

    monkeypatch.setattr("app.workflows.engine.get_adapter", lambda key: SlowAdapter())
    graph_timeout = _simple_graph()
    graph_timeout["nodes"][1]["config"]["timeout_seconds"] = 0.02
    graph_timeout["nodes"][1]["config"]["max_retries"] = 0
    wf_t = client.post("/v1/workflows", json={"name": "Timeout Flow", "graph": graph_timeout}).json()["id"]
    ex_t = client.post(f"/v1/workflows/{wf_t}/execute", json={"input_payload": {"prompt": "Hi"}, "run_async": False}).json()
    assert ex_t["status"] == "failed"


def test_async_execution_sse_and_cancellation(client: TestClient) -> None:
    wf_id = client.post("/v1/workflows", json={"name": "Async Flow", "graph": _simple_graph()}).json()["id"]
    ex = client.post(f"/v1/workflows/{wf_id}/execute", json={"input_payload": {"prompt": "Stream me"}, "run_async": True}).json()
    exec_id = ex["id"]

    with client.stream("GET", f"/v1/workflow-executions/{exec_id}/events") as stream:
        assert stream.status_code == 200
        body = "".join(stream.iter_text())
        assert "event: snapshot" in body or "event: done" in body
        assert '"completed"' in body

    # Cancel a paused execution
    graph_gate = {
        "nodes": [
            {"node_key": "input", "node_type": "input", "name": "In"},
            {"node_key": "gate", "node_type": "human_approval", "name": "Gate"},
            {"node_key": "output", "node_type": "output", "name": "Out"},
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "gate"},
            {"edge_key": "e2", "source_node_key": "gate", "target_node_key": "output"},
        ],
    }
    wf_g = client.post("/v1/workflows", json={"name": "Cancel Gate", "graph": graph_gate}).json()["id"]
    paused = client.post(f"/v1/workflows/{wf_g}/execute", json={"input_payload": {"prompt": "Hold"}, "run_async": False}).json()
    cancelled = client.post(f"/v1/workflow-executions/{paused['id']}/cancel", json={}).json()
    assert cancelled["status"] == "cancelled"
