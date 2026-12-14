import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.persistence import database as persistence
from app.persistence.models import CreditBalanceRow

ALL_TEMPLATE_SLUGS = [
    "ai-research",
    "software-development",
    "code-review",
    "content-creation",
    "document-analysis",
    "data-analysis",
    "marriage-portal",
]


def test_all_seven_system_templates_listed_and_previewable(client: TestClient) -> None:
    templates = client.get("/v1/workflows/templates").json()
    slugs = {t["slug"] for t in templates}
    assert set(ALL_TEMPLATE_SLUGS).issubset(slugs)

    for slug in ALL_TEMPLATE_SLUGS:
        detail = client.get(f"/v1/workflows/templates/{slug}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["validation"]["valid"] is True
        assert body["visibility"] == "system"
        assert len(body["recommended_models"]) >= 1
        assert len(body["required_inputs"]) >= 1


@pytest.mark.parametrize("slug", ALL_TEMPLATE_SLUGS)
def test_every_template_imports_and_executes_end_to_end(client: TestClient, slug: str) -> None:
    imported = client.post(f"/v1/workflows/templates/{slug}/import", json={})
    assert imported.status_code == 201
    wf_id = imported.json()["id"]

    ex_res = client.post(
        f"/v1/workflows/{wf_id}/execute",
        json={"input_payload": {}, "run_async": False},
    )
    assert ex_res.status_code == 202
    ex = ex_res.json()
    assert ex["status"] == "completed"
    assert ex["output_payload"]["output"]
    assert ex["graph"] is not None
    assert ex["version_number"] == 1


def test_save_private_template_and_owner_isolation(client: TestClient) -> None:
    imported = client.post("/v1/workflows/templates/code-review/import", json={}).json()
    saved_tpl = client.post(
        f"/v1/workflows/{imported['id']}/save-template",
        json={
            "name": "My Private Reviewer",
            "category": "Custom",
            "complexity": "medium",
            "use_case": "Custom Python security review",
        },
    )
    assert saved_tpl.status_code == 201
    slug = saved_tpl.json()["slug"]
    assert saved_tpl.json()["visibility"] == "private"
    assert client.get(f"/v1/workflows/templates/{slug}").status_code == 200

    # Another user cannot view or import private template
    client.post("/v1/auth/signup", json={"email": "tpl-other@example.com", "password": "long-unique-password"})
    assert client.get(f"/v1/workflows/templates/{slug}").status_code == 404
    assert client.post(f"/v1/workflows/templates/{slug}/import", json={}).status_code == 404


def test_unified_history_filters_inspection_and_workflow_rerun(client: TestClient) -> None:
    user_id = client.get("/v1/auth/me").json()["id"]
    with persistence.SessionLocal() as db:
        db.execute(
            update(CreditBalanceRow)
            .where(CreditBalanceRow.user_id == user_id)
            .values(monthly_remaining=500)
        )
        db.commit()

    # 1. Create a Chat session & turn
    sid = client.post("/v1/chat/sessions", json={}).json()["id"]
    chat_turn = client.post(
        f"/v1/chat/sessions/{sid}/messages",
        json={"content": "Explain distributed consensus simply.", "preference": "speed"},
    ).json()
    msg_id = chat_turn["assistant_message"]["id"]

    # 2. Create a Single Run
    client.post("/v1/runs", json={"goal": "Summarize event sourcing.", "preference": "cost"})

    # 3. Create an Experiment Labs job
    client.post(
        "/v1/labs",
        json={
            "goal": "Compare outputs",
            "candidates": [{"capability_id": "general-fast"}, {"capability_id": "general-strong"}],
        },
    )

    # 4. Import and execute a Workflow, then edit workflow to v2, then re-run v1 execution!
    wf = client.post("/v1/workflows/templates/ai-research/import", json={}).json()
    ex1 = client.post(
        f"/v1/workflows/{wf['id']}/execute",
        json={"input_payload": {"prompt": "Initial AI research query"}, "run_async": False},
    ).json()
    assert ex1["version_number"] == 1

    # Update workflow to v2
    updated_graph = wf["graph"]
    updated_graph["nodes"][1]["name"] = "Renamed Researcher v2"
    client.put(
        f"/v1/workflows/{wf['id']}",
        json={"name": wf["name"], "description": wf["description"], "graph": updated_graph},
    )

    # Execution 1 inspection still preserves original v1 graph!
    ex1_detail = client.get(f"/v1/workflow-executions/{ex1['id']}").json()
    assert ex1_detail["version_number"] == 1
    assert ex1_detail["graph"]["nodes"][1]["name"] == "Researcher"

    # Re-run with modified input
    rerun = client.post(
        f"/v1/workflow-executions/{ex1['id']}/rerun",
        json={"input_payload": {"prompt": "Modified follow-up query"}, "run_async": False},
    )
    assert rerun.status_code == 202
    assert rerun.json()["input_payload"]["prompt"] == "Modified follow-up query"
    assert rerun.json()["status"] == "completed"

    # Unified History checks
    all_hist = client.get("/v1/history?limit=50").json()
    kinds = {item["kind"] for item in all_hist["items"]}
    assert {"chat_session", "chat_execution", "workflow_execution", "single_run", "experiment"}.issubset(kinds)

    wf_only = client.get("/v1/history?kind=workflow_execution&workflow_name=Research").json()
    assert wf_only["total"] == 2
    assert all(i["kind"] == "workflow_execution" for i in wf_only["items"])

    search_hit = client.get("/v1/history?q=distributed+consensus").json()
    assert search_hit["total"] >= 1

    # Chat execution detail inspection
    chat_detail = client.get(f"/v1/history/chat-executions/{msg_id}")
    assert chat_detail.status_code == 200
    assert chat_detail.json()["request_prompt"] == "Explain distributed consensus simply."
    assert chat_detail.json()["routing_decision"]["task_type"] == "explain"

    # Pagination
    p1 = client.get("/v1/history?limit=2&offset=0").json()
    p2 = client.get("/v1/history?limit=2&offset=2").json()
    assert len(p1["items"]) == 2
    assert p1["items"][0]["id"] != p2["items"][0]["id"]

    # Owner isolation on chat inspection
    client.post("/v1/auth/signup", json={"email": "hist-other@example.com", "password": "long-unique-password"})
    assert client.get(f"/v1/history/chat-executions/{msg_id}").status_code == 404
    assert client.get("/v1/history").json()["total"] == 0
