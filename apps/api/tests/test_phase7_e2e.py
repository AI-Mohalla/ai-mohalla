"""Phase 7 end-to-end integration, workflow stress, concurrency, billing, and security tests."""
import json
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.auth import _attempts
from app.billing.gateway import SANDBOX_TEST_SECRET, compute_hmac_sha256
from app.main import app
from app.persistence import database as persistence
from app.persistence.models import WorkflowExecutionRow, WorkflowRow
from app.workflows import engine as wf_engine
from app.workflows.expressions import evaluate_condition
from app.workflows.tools import _assert_safe_public_url


def _signup_client(email: str, password: str = "StrongPass!2026") -> TestClient:
    _attempts.clear()
    tc = TestClient(app)
    res = tc.post("/v1/auth/signup", json={"email": email, "password": password})
    assert res.status_code in (200, 201), res.text
    return tc


def _webhook_headers(raw_body: bytes, event_id: str) -> dict[str, str]:
    sig = compute_hmac_sha256(SANDBOX_TEST_SECRET, raw_body)
    return {
        "content-type": "application/json",
        "x-razorpay-signature": sig,
        "x-razorpay-event-id": event_id,
    }


def _upgrade_to_pro(tc: TestClient) -> dict:
    checkout = tc.post("/v1/billing/checkout/subscription", json={"plan_id": "pro"})
    assert checkout.status_code in (200, 201), checkout.text
    body = checkout.json()
    sc = body["sandbox_checkout"]
    verify = tc.post(
        "/v1/billing/payments/verify",
        json={
            "payment_id": body["payment_id"],
            "gateway_order_id": body["order_id"],
            "gateway_payment_id": sc["gateway_payment_id"],
            "gateway_signature": sc["gateway_signature"],
        },
    )
    assert verify.status_code == 200, verify.text
    return verify.json()["dashboard"]


def test_scenario_a_new_user_free_plan_simple_chat_and_credits(client: TestClient) -> None:
    """Scenario A: signup -> Free 100 credits -> simple Chat -> trace -> credit deduction."""
    user_client = _signup_client(f"scenario_a_{uuid4().hex[:8]}@example.com")

    dash = user_client.get("/v1/billing/dashboard").json()
    assert dash["plan"]["id"] == "free"
    assert dash["credits"]["monthly_remaining"] == 100
    assert dash["credits"]["total_remaining"] == 100

    sess = user_client.post(
        "/v1/chat/sessions",
        json={"title": "Simple ML Question", "default_preference": "balanced"},
    )
    assert sess.status_code == 201, sess.text
    sess_id = sess.json()["id"]

    turn = user_client.post(
        f"/v1/chat/sessions/{sess_id}/messages",
        json={"content": "Explain gradient descent in simple terms.", "preference": "balanced"},
    )
    assert turn.status_code == 200, turn.text
    assistant = turn.json()["assistant_message"]
    assert assistant["status"] == "succeeded"
    assert assistant["routing_decision"]["task_type"] == "explain"
    assert len(assistant["execution_trace"]) >= 1
    assert assistant["credits_used"] >= 1

    after_dash = user_client.get("/v1/billing/dashboard").json()
    assert after_dash["credits"]["total_remaining"] == 100 - assistant["credits_used"]
    assert len(after_dash["transactions"]) >= 2


def test_scenario_b_complex_chat_plan_estimate_multistep_and_inspection(client: TestClient) -> None:
    """Scenario B: complex request -> pre-execution plan -> multi-step execution -> trace & billing."""
    user_client = _signup_client(f"scenario_b_{uuid4().hex[:8]}@example.com")
    prompt = (
        "Research how to build a multi-tenant AI SaaS platform, design the microservices "
        "architecture, database schema, security controls, and provide a complete technical implementation plan."
    )

    est = user_client.post(
        "/v1/billing/estimate/chat",
        json={"content": prompt, "preference": "quality"},
    )
    assert est.status_code == 200, est.text
    est_data = est.json()
    assert est_data["complexity"] == "complex"
    assert len(est_data["steps"]) >= 2
    assert est_data["sufficient_balance"] is True

    sess = user_client.post(
        "/v1/chat/sessions",
        json={"title": "Complex Architecture", "default_preference": "quality"},
    ).json()
    turn = user_client.post(
        f"/v1/chat/sessions/{sess['id']}/messages",
        json={"content": prompt, "preference": "quality"},
    )
    assert turn.status_code == 200, turn.text
    msg = turn.json()["assistant_message"]
    assert len(msg["execution_trace"]) >= 2
    assert msg["routing_decision"]["strategy"] == "multi_step"

    detail = user_client.get(f"/v1/history/chat-executions/{msg['id']}")
    assert detail.status_code == 200, detail.text
    d = detail.json()
    assert len(d["execution_trace"]) >= 2
    assert d["credits_used"] == msg["credits_used"]

    dash = user_client.get("/v1/billing/dashboard").json()
    assert len(dash["analytics"]["by_model"]) >= 1


def test_scenario_c_developer_workflow_persistence_loop_and_history(client: TestClient) -> None:
    """Scenario C: create workflow -> persist/reload -> execute with feedback loop -> inspect history."""
    pro_client = _signup_client(f"scenario_c_{uuid4().hex[:8]}@example.com")
    _upgrade_to_pro(pro_client)

    graph = {
        "nodes": [
            {
                "node_key": "input_1",
                "node_type": "input",
                "name": "Project Brief",
                "position": {"x": 0, "y": 100},
                "config": {"default_prompt": "Build an invoicing API"},
            },
            {
                "node_key": "developer",
                "node_type": "ai_agent",
                "name": "Developer",
                "position": {"x": 220, "y": 100},
                "config": {
                    "role": "Backend Engineer",
                    "model_registry_id": "openai-gpt-4o-mini",
                    "system_instructions": "Draft the solution specification.",
                    "prompt_template": "Build spec for: {{input_1.prompt}} Feedback: {{reviewer.output}}",
                    "output_format": "markdown",
                },
            },
            {
                "node_key": "reviewer",
                "node_type": "ai_agent",
                "name": "Reviewer",
                "position": {"x": 440, "y": 100},
                "config": {
                    "role": "Code Reviewer",
                    "model_registry_id": "openai-gpt-4o-mini",
                    "system_instructions": "Review carefully.",
                    "prompt_template": "Review draft: {{developer.output}}",
                    "output_format": "json",
                },
            },
            {
                "node_key": "cond_1",
                "node_type": "conditional",
                "name": "Approved?",
                "position": {"x": 660, "y": 100},
                "config": {
                    "field": "developer.iteration",
                    "operator": "gte",
                    "value": 2,
                    "max_iterations": 3,
                },
            },
            {
                "node_key": "out_1",
                "node_type": "output",
                "name": "Final Spec",
                "position": {"x": 880, "y": 100},
                "config": {"output_template": "Approved spec:\n{{developer.output}}"},
            },
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input_1", "target_node_key": "developer"},
            {"edge_key": "e2", "source_node_key": "developer", "target_node_key": "reviewer"},
            {"edge_key": "e3", "source_node_key": "reviewer", "target_node_key": "cond_1"},
            {"edge_key": "e4", "source_node_key": "cond_1", "target_node_key": "out_1", "source_handle": "true"},
            {"edge_key": "e5", "source_node_key": "cond_1", "target_node_key": "developer", "source_handle": "false"},
        ],
    }
    created = pro_client.post(
        "/v1/workflows",
        json={"name": "Loop Test Flow", "description": "Verifies reload & loop", "graph": graph},
    )
    assert created.status_code == 201, created.text
    wf_id = created.json()["id"]

    # Confirm persistence across reload
    reloaded = pro_client.get(f"/v1/workflows/{wf_id}")
    assert reloaded.status_code == 200
    assert len(reloaded.json()["graph"]["nodes"]) == 5

    exec_res = pro_client.post(
        f"/v1/workflows/{wf_id}/execute",
        json={"input_payload": {"prompt": "Create invoice microservice"}, "run_async": False},
    )
    assert exec_res.status_code == 202, exec_res.text
    exec_data = exec_res.json()
    assert exec_data["status"] == "completed"
    # Mock reviewer rejects iteration 1 then approves iteration 2 -> developer runs twice
    dev_runs = [n for n in exec_data["node_executions"] if n["node_key"] == "developer"]
    assert len(dev_runs) == 2

    hist = pro_client.get("/v1/history?kind=workflow_execution").json()
    assert any(item["id"] == exec_data["id"] for item in hist["items"])


def test_scenario_d_templates_preview_import_customize_and_run(client: TestClient) -> None:
    """Scenario D: inspect all 7 templates -> import marriage portal -> customize -> save & execute."""
    pro_client = _signup_client(f"scenario_d_{uuid4().hex[:8]}@example.com")
    _upgrade_to_pro(pro_client)

    templates = pro_client.get("/v1/workflows/templates").json()
    slugs = {t["slug"] for t in templates}
    expected = {
        "ai-research",
        "software-development",
        "code-review",
        "content-creation",
        "document-analysis",
        "data-analysis",
        "marriage-portal",
    }
    assert expected.issubset(slugs)

    for slug in expected:
        preview = pro_client.get(f"/v1/workflows/templates/{slug}")
        assert preview.status_code == 200, slug
        assert len(preview.json()["graph"]["nodes"]) >= 4

    imported = pro_client.post("/v1/workflows/templates/marriage-portal/import", json={})
    assert imported.status_code == 201, imported.text
    wf = imported.json()

    # Customize one agent prompt & name and save new version
    for node in wf["graph"]["nodes"]:
        if node["node_type"] == "ai_agent":
            node["config"]["system_instructions"] = (
                node["config"].get("system_instructions", "") + " Include accessibility notes."
            )
            break
    updated = pro_client.put(
        f"/v1/workflows/{wf['id']}",
        json={"name": f"{wf['name']} Custom", "description": wf["description"], "graph": wf["graph"]},
    )
    assert updated.status_code == 200
    assert updated.json()["version_number"] == 2

    run_res = pro_client.post(
        f"/v1/workflows/{wf['id']}/execute",
        json={"input_payload": {"prompt": "Community matchmaking portal"}, "run_async": False},
    )
    assert run_res.status_code == 202, run_res.text
    assert run_res.json()["status"] == "completed"


def test_scenario_e_billing_pack_webhooks_failure_and_renewal(client: TestClient) -> None:
    """Scenario E: Free limits -> pack checkout & verify -> simulated fail -> webhooks idempotency & renewal."""
    user_client = _signup_client(f"scenario_e_{uuid4().hex[:8]}@example.com")
    me = user_client.get("/v1/auth/me").json()

    # 1. Free plan blocks workflows above max_workflow_nodes (10)
    nodes = [{"node_key": "in", "node_type": "input", "name": "In", "config": {"default_prompt": "x"}}]
    edges = []
    for idx in range(1, 10):
        nodes.append({
            "node_key": f"u{idx}",
            "node_type": "utility",
            "name": f"U{idx}",
            "config": {"operation": "format_template", "template": "step"},
        })
        prev = "in" if idx == 1 else f"u{idx-1}"
        edges.append({"edge_key": f"e{idx}", "source_node_key": prev, "target_node_key": f"u{idx}"})
    nodes.append({"node_key": "out", "node_type": "output", "name": "Out", "config": {}})
    edges.append({"edge_key": "e_last", "source_node_key": "u9", "target_node_key": "out"})

    wf_res = user_client.post(
        "/v1/workflows",
        json={"name": "Over Node Limit", "description": "", "graph": {"nodes": nodes, "edges": edges}},
    )
    assert wf_res.status_code == 403
    assert "up to 10 nodes" in wf_res.json()["detail"]

    # 2. Credit pack checkout + verify adds purchased credits separately
    pack_resp = user_client.post("/v1/billing/checkout/pack", json={"pack_id": "pack-starter"})
    assert pack_resp.status_code == 201, pack_resp.text
    pack_checkout = pack_resp.json()
    sc = pack_checkout["sandbox_checkout"]
    verify_ok = user_client.post(
        "/v1/billing/payments/verify",
        json={
            "payment_id": pack_checkout["payment_id"],
            "gateway_order_id": pack_checkout["order_id"],
            "gateway_payment_id": sc["gateway_payment_id"],
            "gateway_signature": sc["gateway_signature"],
        },
    )
    assert verify_ok.status_code == 200
    assert verify_ok.json()["dashboard"]["credits"]["purchased_remaining"] == 500

    # 3. Simulated payment failure returns 402 and does not credit user
    fail_checkout = user_client.post("/v1/billing/checkout/pack", json={"pack_id": "pack-starter"}).json()
    fail_verify = user_client.post(
        "/v1/billing/payments/verify",
        json={
            "payment_id": fail_checkout["payment_id"],
            "gateway_order_id": fail_checkout["order_id"],
            "gateway_payment_id": "pay_fail_1",
            "gateway_signature": "ignored",
            "simulate_failure": True,
        },
    )
    assert fail_verify.status_code == 402

    # 4. Invalid webhook signature returns 401
    bad_wh = user_client.post("/v1/billing/webhooks/razorpay", content=b"{}", headers={"x-razorpay-signature": "bad"})
    assert bad_wh.status_code == 401

    # 5. Webhook subscription.halted -> past_due; duplicate event ignored
    halted_payload = json.dumps({
        "id": "evt_halt_1",
        "event": "subscription.halted",
        "payload": {"subscription": {"entity": {"notes": {"user_id": me["id"]}}}},
    }).encode("utf-8")
    wh1 = user_client.post("/v1/billing/webhooks/razorpay", content=halted_payload, headers=_webhook_headers(halted_payload, "evt_halt_1"))
    assert wh1.status_code == 200
    assert wh1.json()["status"] == "processed"
    wh_dup = user_client.post("/v1/billing/webhooks/razorpay", content=halted_payload, headers=_webhook_headers(halted_payload, "evt_halt_1"))
    assert wh_dup.status_code == 200
    assert wh_dup.json()["status"] == "duplicate_ignored"
    assert user_client.get("/v1/billing/dashboard").json()["subscription"]["status"] == "past_due"

    # 6. Renewal webhook restores monthly credits while preserving 500 purchased credits
    charge_payload = json.dumps({
        "id": "evt_charge_1",
        "event": "subscription.charged",
        "payload": {"subscription": {"entity": {"notes": {"user_id": me["id"]}}}},
    }).encode("utf-8")
    wh2 = user_client.post("/v1/billing/webhooks/razorpay", content=charge_payload, headers=_webhook_headers(charge_payload, "evt_charge_1"))
    assert wh2.status_code == 200
    credits_after = user_client.get("/v1/billing/dashboard").json()["credits"]
    assert credits_after["monthly_remaining"] == 100
    assert credits_after["purchased_remaining"] == 500


def test_large_workflow_stress_and_concurrency_limit(client: TestClient) -> None:
    """Stress test 20-node linear workflow & verify plan max_concurrency enforcement."""
    pro_client = _signup_client(f"stress_{uuid4().hex[:8]}@example.com")
    _upgrade_to_pro(pro_client)

    nodes = [{"node_key": "n0", "node_type": "input", "name": "Start", "config": {"default_prompt": "Stress test"}}]
    edges = []
    for idx in range(1, 19):
        nid = f"n{idx}"
        prev = f"n{idx-1}"
        nodes.append({
            "node_key": nid,
            "node_type": "utility",
            "name": f"Step {idx}",
            "config": {"operation": "format_template", "template": f"S{idx}: {{{{{prev}.output}}}}"},
        })
        edges.append({"edge_key": f"e{idx}", "source_node_key": prev, "target_node_key": nid})
    nodes.append({
        "node_key": "n19",
        "node_type": "output",
        "name": "Done",
        "config": {"output_template": "{{n18.output}}"},
    })
    edges.append({"edge_key": "e19", "source_node_key": "n18", "target_node_key": "n19"})

    wf = pro_client.post(
        "/v1/workflows",
        json={"name": "20-Node Pipeline", "description": "", "graph": {"nodes": nodes, "edges": edges}},
    )
    assert wf.status_code == 201, wf.text
    wf_id = wf.json()["id"]
    exec_res = pro_client.post(
        f"/v1/workflows/{wf_id}/execute",
        json={"input_payload": {"prompt": "Go"}, "run_async": False},
    )
    assert exec_res.status_code == 202, exec_res.text
    assert exec_res.json()["status"] == "completed"
    assert len(exec_res.json()["node_executions"]) == 20

    # Verify Free plan concurrency cap (max_concurrency=1) blocks when 1 execution is running
    free_client = _signup_client(f"conc_{uuid4().hex[:8]}@example.com")
    free_me = free_client.get("/v1/auth/me").json()
    simple_graph = {
        "nodes": [
            {"node_key": "in", "node_type": "input", "name": "In", "config": {"default_prompt": "hi"}},
            {"node_key": "out", "node_type": "output", "name": "Out", "config": {}},
        ],
        "edges": [{"edge_key": "e1", "source_node_key": "in", "target_node_key": "out"}],
    }
    fwf = free_client.post("/v1/workflows", json={"name": "Simple", "description": "", "graph": simple_graph}).json()
    with persistence.SessionLocal() as db:
        db_wf = db.get(WorkflowRow, fwf["id"])
        assert db_wf is not None and db_wf.current_version_id is not None
        db.add(
            WorkflowExecutionRow(
                id=str(uuid4()),
                workflow_id=db_wf.id,
                version_id=db_wf.current_version_id,
                user_id=free_me["id"],
                status="running",
                input_payload={"prompt": "running"},
                started_at=datetime.now(timezone.utc),
            )
        )
        db.commit()

    blocked = free_client.post(f"/v1/workflows/{fwf['id']}/execute", json={"input_payload": {}, "run_async": False})
    assert blocked.status_code == 403
    assert "concurrent workflow execution" in blocked.json()["detail"].lower()


def test_security_audit_isolation_ssrf_sanitization_and_injection(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify cross-user isolation, SSRF protection, safe regex/graph bounds, SQLi/XSS & error sanitization."""
    alice = _signup_client(f"alice_{uuid4().hex[:8]}@example.com")
    bob = _signup_client(f"bob_{uuid4().hex[:8]}@example.com")

    xss_name = "<script>alert('xss')</script> Flow"
    graph = {
        "nodes": [
            {"node_key": "in", "node_type": "input", "name": "In", "config": {"default_prompt": "<img onerror=alert(1)>"}},
            {"node_key": "out", "node_type": "output", "name": "Out", "config": {}},
        ],
        "edges": [{"edge_key": "e1", "source_node_key": "in", "target_node_key": "out"}],
    }
    alice_wf = alice.post("/v1/workflows", json={"name": xss_name, "description": "", "graph": graph}).json()
    alice_exec = alice.post(f"/v1/workflows/{alice_wf['id']}/execute", json={"input_payload": {}, "run_async": False}).json()

    # Cross-user isolation across workflows, executions, and billing
    assert bob.get(f"/v1/workflows/{alice_wf['id']}").status_code == 404
    assert bob.delete(f"/v1/workflows/{alice_wf['id']}", headers={"content-type": "application/json"}).status_code == 404
    assert bob.put(f"/v1/workflows/{alice_wf['id']}", json={"name": "Hijack", "description": "", "graph": graph}).status_code == 404
    assert bob.get(f"/v1/workflow-executions/{alice_exec['id']}").status_code == 404
    assert bob.post(f"/v1/workflows/{alice_wf['id']}/execute", json={"input_payload": {}, "run_async": False}).status_code == 404

    alice_pay = alice.post("/v1/billing/checkout/pack", json={"pack_id": "pack-starter"}).json()
    assert bob.post(
        "/v1/billing/payments/verify",
        json={
            "payment_id": alice_pay["payment_id"],
            "gateway_order_id": alice_pay["order_id"],
            "gateway_payment_id": "pay_x",
            "gateway_signature": "sig_x",
        },
    ).status_code == 404

    # SQL injection payload in search query is safely parameterized & returns empty for Bob
    sqli = bob.get("/v1/history", params={"q": "' OR '1'='1'; DROP TABLE users; --"})
    assert sqli.status_code == 200
    assert all(item["title"] != xss_name for item in sqli.json()["items"])

    # Oversized graph (>100 nodes) rejected cleanly at validation layer
    oversized = {
        "nodes": [
            {"node_key": f"n{i}", "node_type": "input" if i == 0 else "output", "name": f"N{i}", "config": {}}
            for i in range(105)
        ],
        "edges": [],
    }
    over_res = alice.post("/v1/workflows", json={"name": "Too Big", "description": "", "graph": oversized})
    assert over_res.status_code == 422

    # Invalid regex pattern in condition fails safely with ValueError
    with pytest.raises(ValueError, match="Invalid condition regex pattern"):
        evaluate_condition({"field": "output", "operator": "regex_match", "value": "[unclosed"}, {"output": "abc"})

    # SSRF guard blocks non-HTTPS, localhost, loopback, link-local metadata IP
    for bad_url in [
        "http://example.com",
        "https://localhost/secret",
        "https://127.0.0.1/admin",
        "https://169.254.169.254/latest/meta-data/",
        "https://user:pass@example.com/private",
    ]:
        with pytest.raises(ValueError):
            _assert_safe_public_url(bad_url)

    # Sanitized internal workflow exception never exposes raw error text to user
    async def _boom(*args, **kwargs):
        raise RuntimeError("postgresql://secret_user:secret_pass@internal-db:5432/prod")

    monkeypatch.setattr(wf_engine, "_execute_agent_with_retries", _boom)
    agent_graph = {
        "nodes": [
            {"node_key": "in", "node_type": "input", "name": "In", "config": {"default_prompt": "hi"}},
            {"node_key": "dev", "node_type": "ai_agent", "name": "Dev", "config": {"role": "Dev"}},
            {"node_key": "out", "node_type": "output", "name": "Out", "config": {}},
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "in", "target_node_key": "dev"},
            {"edge_key": "e2", "source_node_key": "dev", "target_node_key": "out"},
        ],
    }
    wf_boom = alice.post("/v1/workflows", json={"name": "Sanitize Err", "description": "", "graph": agent_graph}).json()
    exec_boom = alice.post(f"/v1/workflows/{wf_boom['id']}/execute", json={"input_payload": {}, "run_async": False}).json()
    assert exec_boom["status"] == "failed"
    assert exec_boom["error"] == "Workflow execution encountered an internal error."
    assert "secret_pass" not in str(exec_boom)
