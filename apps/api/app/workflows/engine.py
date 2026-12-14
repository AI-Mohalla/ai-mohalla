"""Backend multi-agent Workflow Execution Engine with branching, loops, approvals, and live logging."""
import asyncio
import json
import logging
from collections import defaultdict, deque
from datetime import datetime, timezone
from time import perf_counter
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.billing.credits import (
    CreditReservation,
    calculate_model_cost,
    release_reservation,
    reserve_credits,
    settle_reservation,
)
from app.billing.service import (
    enforce_plan_workflow_limits,
    is_model_allowed_for_plan,
    record_usage,
)
from app.config import settings
from app.domain.models import ModelSpec
from app.persistence.models import (
    CreditTransactionRow,
    ExecutionLogRow,
    NodeExecutionRow,
    UsageRecordRow,
    WorkflowExecutionRow,
    WorkflowRow,
    WorkflowVersionRow,
)
from app.providers.base import CompletionRequest, ProviderError
from app.providers.factory import get_adapter, get_adapter_for_user, has_active_user_provider
from app.registry.models_catalog import models_for_user, models_from_rows
from app.workflows.expressions import (
    evaluate_condition,
    extract_template_references,
    parse_json_payload,
    render_template,
)
from app.workflows.schemas import WorkflowEdgeSpec, WorkflowGraph, WorkflowNodeSpec, WorkflowNodeType
from app.workflows.tools import execute_tool
from app.workflows.validator import estimate_workflow_credits, validate_workflow_graph

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _log(
    db: Session,
    execution_id: str,
    message: str,
    *,
    level: str = "info",
    node_execution_id: str | None = None,
    node_key: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        ExecutionLogRow(
            id=str(uuid4()),
            workflow_execution_id=execution_id,
            node_execution_id=node_execution_id,
            node_key=node_key,
            level=level,
            message=message,
            details=details,
        )
    )
    db.commit()


def _predecessor_context(
    node: WorkflowNodeSpec,
    incoming_edges: list[WorkflowEdgeSpec],
    context: dict[str, Any],
) -> dict[str, Any]:
    """Collect explicit input_mapping, template-referenced nodes, and connected predecessor outputs."""
    data: dict[str, Any] = {}
    if "input" in context:
        data["input"] = context["input"]
    for edge in incoming_edges:
        src = edge.source_node_key
        if src in context:
            data[src] = context[src]
    for field in ("prompt_template", "system_instructions", "output_template", "template", "tool_input"):
        for ref in extract_template_references(str(node.config.get(field) or "")):
            root = ref.split(".")[0]
            if root in context:
                data[root] = context[root]
    for target_field, expr in (node.input_mapping or {}).items():
        if isinstance(expr, str):
            data[target_field] = render_template(expr, context)
        else:
            data[target_field] = expr
    return data


def _build_agent_prompt(
    node: WorkflowNodeSpec,
    incoming_edges: list[WorkflowEdgeSpec],
    context: dict[str, Any],
) -> str:
    template = str(node.config.get("prompt_template") or "").strip()
    if template:
        return render_template(template, context)

    sections: list[str] = []
    if "input" in context and isinstance(context["input"], dict):
        prompt_val = context["input"].get("prompt") or context["input"].get("output") or ""
        if prompt_val:
            sections.append(f"Workflow Goal:\n{prompt_val}")
    for edge in incoming_edges:
        src_data = context.get(edge.source_node_key)
        if isinstance(src_data, dict):
            out = src_data.get("output") or src_data.get("text") or ""
            if out and edge.source_node_key != "input":
                sections.append(f"Input from {edge.source_node_key}:\n{out}")
    return "\n\n".join(sections) if sections else "Accomplish your assigned role."


def _select_model_for_agent(
    node: WorkflowNodeSpec, models_by_id: dict[str, ModelSpec], all_models: list[ModelSpec]
) -> ModelSpec:
    reg_id = str(node.config.get("model_registry_id") or "").strip()
    if reg_id and reg_id in models_by_id:
        return models_by_id[reg_id]
    provider = str(node.config.get("provider_key") or "").strip()
    model_id = str(node.config.get("model_id") or "").strip()
    for m in all_models:
        if m.provider_key == provider and m.model_id == model_id:
            return m
    if all_models:
        return next((m for m in all_models if m.is_default), all_models[0])
    return ModelSpec(
        id="fallback-default",
        name="Default Model",
        provider_key=provider or "openai_compatible",
        model_id=model_id or settings.mohalla_fast_model,
        supported_tasks=["other"],
        quality_tier=2,
        cost_tier=2,
        latency_tier=2,
    )


def _compute_forward_parents(
    graph: WorkflowGraph,
) -> dict[str, set[str]]:
    """Identify forward (non-loop-back) dependencies from Input nodes via BFS layers."""
    outgoing: dict[str, list[str]] = defaultdict(list)
    for edge in graph.edges:
        outgoing[edge.source_node_key].append(edge.target_node_key)

    inputs = [n.node_key for n in graph.nodes if n.node_type == WorkflowNodeType.INPUT]
    depth: dict[str, int] = {}
    q: deque[str] = deque()
    for inp in inputs:
        depth[inp] = 0
        q.append(inp)
    while q:
        curr = q.popleft()
        for nxt in outgoing.get(curr, []):
            if nxt not in depth:
                depth[nxt] = depth[curr] + 1
                q.append(nxt)

    forward_parents: dict[str, set[str]] = defaultdict(set)
    for edge in graph.edges:
        if depth.get(edge.source_node_key, 0) < depth.get(edge.target_node_key, 9999):
            forward_parents[edge.target_node_key].add(edge.source_node_key)
    return forward_parents


def create_workflow_execution(
    db: Session,
    *,
    workflow: WorkflowRow,
    version: WorkflowVersionRow,
    user_id: str,
    input_payload: dict[str, Any],
) -> WorkflowExecutionRow:
    graph = WorkflowGraph.model_validate(version.graph_json)
    models = models_for_user(db, user_id)
    models_by_id = {m.id: m for m in models}
    validation = validate_workflow_graph(graph, models_by_id)
    if not validation.valid:
        msg = "; ".join(issue.message for issue in validation.issues)
        raise ValueError(f"Workflow graph is invalid: {msg}")

    plan = enforce_plan_workflow_limits(db, user_id, len(graph.nodes), check_execution=True)
    for node in graph.nodes:
        if node.node_type == WorkflowNodeType.AI_AGENT:
            spec = _select_model_for_agent(node, models_by_id, models)
            if not is_model_allowed_for_plan(plan, spec):
                from app.billing.service import PlanLimitError

                raise PlanLimitError(
                    f"Model '{spec.name}' requires the {spec.min_plan_tier.title()} plan."
                )

    est_credits, _, _ = estimate_workflow_credits(graph, models_by_id)
    exec_id = str(uuid4())
    reserve_credits(
        db,
        user_id,
        amount=est_credits,
        reference_type="workflow_execution",
        reference_id=exec_id,
        idempotency_key=f"reserve:wf:{exec_id}",
        description=f"Reserve credits for workflow '{workflow.name}'",
    )

    exec_row = WorkflowExecutionRow(
        id=exec_id,
        workflow_id=workflow.id,
        version_id=version.id,
        user_id=user_id,
        status="pending",
        input_payload=input_payload,
        estimated_credits=est_credits,
    )
    db.add(exec_row)
    db.flush()

    for node in graph.nodes:
        db.add(
            NodeExecutionRow(
                id=str(uuid4()),
                workflow_execution_id=exec_row.id,
                node_key=node.node_key,
                node_type=node.node_type.value,
                node_name=node.name,
                iteration=1,
                status="pending",
            )
        )
    db.commit()
    db.refresh(exec_row)
    return exec_row


def _load_wf_reservation(db: Session, user_id: str, execution_id: str) -> CreditReservation:
    tx = db.scalar(
        select(CreditTransactionRow).where(
            CreditTransactionRow.user_id == user_id,
            CreditTransactionRow.idempotency_key == f"reserve:wf:{execution_id}",
        )
    )
    if tx is None:
        return CreditReservation(
            idempotency_key=f"reserve:wf:{execution_id}",
            reserved_amount=0,
            from_monthly=0,
            from_purchased=0,
        )
    meta = tx.metadata_json or {}
    return CreditReservation(
        idempotency_key=f"reserve:wf:{execution_id}",
        reserved_amount=abs(tx.amount),
        from_monthly=int(meta.get("from_monthly", 0)),
        from_purchased=int(meta.get("from_purchased", 0)),
    )


async def run_workflow_execution(
    db: Session,
    execution_id: str,
    *,
    resume_decision: dict[str, Any] | None = None,
) -> WorkflowExecutionRow:
    """Execute or resume a persisted workflow execution against its saved version graph."""
    exec_row = db.get(WorkflowExecutionRow, execution_id)
    if exec_row is None:
        raise ValueError("Workflow execution not found.")
    version = db.get(WorkflowVersionRow, exec_row.version_id)
    if version is None:
        raise ValueError("Workflow version not found.")

    graph = WorkflowGraph.model_validate(version.graph_json)
    nodes_by_key = {n.node_key: n for n in graph.nodes}
    outgoing: dict[str, list[WorkflowEdgeSpec]] = defaultdict(list)
    incoming: dict[str, list[WorkflowEdgeSpec]] = defaultdict(list)
    for edge in graph.edges:
        outgoing[edge.source_node_key].append(edge)
        incoming[edge.target_node_key].append(edge)
    forward_parents = _compute_forward_parents(graph)

    models = models_for_user(db, exec_row.user_id)
    models_by_id = {m.id: m for m in models}

    if resume_decision and exec_row.checkpoint_state:
        state = dict(exec_row.checkpoint_state)
        context: dict[str, Any] = dict(state.get("context") or {})
        loop_counts: dict[str, int] = dict(state.get("loop_counts") or {})
        visit_counts: dict[str, int] = dict(state.get("visit_counts") or {})
        queue: deque[str] = deque(state.get("queue") or [])
        paused_key = exec_row.paused_node_key
        if paused_key:
            queue.appendleft(paused_key)
        exec_row.status = "running"
        exec_row.paused_node_key = None
        exec_row.checkpoint_state = None
        db.commit()
        _log(db, execution_id, f"Resumed workflow execution from approval gate '{paused_key}'.", node_key=paused_key)
    else:
        context = {"input": dict(exec_row.input_payload)}
        loop_counts = {}
        visit_counts = {}
        inputs = [n.node_key for n in graph.nodes if n.node_type == WorkflowNodeType.INPUT]
        queue = deque(inputs)
        exec_row.status = "running"
        exec_row.started_at = exec_row.started_at or _utcnow()
        db.commit()
        _log(db, execution_id, "Started workflow execution.")

    total_started = perf_counter()
    deadline_seconds = settings.workflow_max_execution_seconds
    deferred_counts: dict[str, int] = defaultdict(int)

    try:
        while queue:
            db.refresh(exec_row)
            if exec_row.cancel_requested:
                exec_row.status = "cancelled"
                exec_row.finished_at = _utcnow()
                exec_row.duration_ms = int((perf_counter() - total_started) * 1000)
                _finalize_pending_as_skipped(db, execution_id)
                db.commit()
                reservation = _load_wf_reservation(db, exec_row.user_id, execution_id)
                if exec_row.total_credits > 0:
                    exec_row.total_credits = settle_reservation(
                        db,
                        exec_row.user_id,
                        reservation=reservation,
                        actual_credits=exec_row.total_credits,
                        reference_type="workflow_execution",
                        reference_id=execution_id,
                        idempotency_key=f"settle:wf:{execution_id}",
                        description="Settle completed nodes prior to cancellation",
                    )
                else:
                    release_reservation(
                        db,
                        exec_row.user_id,
                        reservation=reservation,
                        reference_type="workflow_execution",
                        reference_id=execution_id,
                        idempotency_key=f"refund:wf:{execution_id}",
                        description="Release reservation on workflow cancellation",
                    )
                _log(db, execution_id, "Workflow execution cancelled by user.", level="warn")
                return exec_row

            if (perf_counter() - total_started) > deadline_seconds:
                raise TimeoutError("Workflow exceeded maximum execution time.")

            node_key = queue.popleft()
            node = nodes_by_key.get(node_key)
            if node is None:
                continue

            # Wait for forward dependencies if this is a non-loop initial arrival.
            if visit_counts.get(node_key, 0) == 0:
                missing_parents = [
                    p for p in forward_parents.get(node_key, set())
                    if p not in context
                ]
                if missing_parents:
                    # Only defer if missing parents exist in queue; avoid infinite deferral.
                    if any(p in queue for p in missing_parents) and deferred_counts[node_key] < 20:
                        deferred_counts[node_key] += 1
                        queue.append(node_key)
                        continue

            iteration = visit_counts.get(node_key, 0) + 1
            visit_counts[node_key] = iteration

            node_exec = _acquire_node_execution(db, execution_id, node, iteration)
            node_input = _predecessor_context(node, incoming.get(node_key, []), context)
            node_exec.status = "running"
            node_exec.input_data = node_input
            node_exec.started_at = _utcnow()
            db.commit()

            _log(
                db,
                execution_id,
                f"Executing {node.node_type.value} node '{node.name}' (iteration {iteration}).",
                node_execution_id=node_exec.id,
                node_key=node_key,
            )

            node_started = perf_counter()
            next_edges: list[WorkflowEdgeSpec] = outgoing.get(node_key, [])

            if node.node_type == WorkflowNodeType.INPUT:
                prompt_val = str(
                    exec_row.input_payload.get("prompt")
                    or node.config.get("default_prompt")
                    or ""
                )
                output_obj = {
                    **exec_row.input_payload,
                    "prompt": prompt_val,
                    "output": prompt_val,
                    "text": prompt_val,
                }
                context["input"] = output_obj
                context[node_key] = output_obj
                node_exec.output_data = output_obj

            elif node.node_type == WorkflowNodeType.AI_AGENT:
                spec = _select_model_for_agent(node, models_by_id, models)
                node_exec.model_used = spec.model_id
                node_exec.provider_key = spec.provider_key
                db.commit()

                prompt_text = _build_agent_prompt(node, incoming.get(node_key, []), context)
                raw_sys = str(node.config.get("system_instructions") or "").strip()
                rendered_sys = render_template(raw_sys, context) if raw_sys else ""
                role_name = str(node.config.get("role") or "Assistant").strip()
                user_has_live = has_active_user_provider(db, exec_row.user_id, spec.provider_key)
                if settings.provider_mode == "mock" and not user_has_live:
                    role_tag = f"wf_role:{role_name.lower()} "
                    system_prompt = f"{role_tag}{rendered_sys}".strip()
                else:
                    system_prompt = rendered_sys or f"You are a {role_name}. Follow instructions carefully."

                node_exec.input_data = {**node_input, "prompt": prompt_text}
                db.commit()

                temperature = float(node.config.get("temperature", 0.3))
                max_tokens = int(node.config.get("max_output_tokens", 2048))
                timeout_sec = float(node.config.get("timeout_seconds", settings.provider_timeout_seconds))
                max_retries = int(node.config.get("max_retries", 1))
                output_format = str(node.config.get("output_format") or "text")

                result, retries_used = await _execute_agent_with_retries(
                    db=db,
                    user_id=exec_row.user_id,
                    execution_id=execution_id,
                    node_exec=node_exec,
                    spec=spec,
                    prompt=prompt_text,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout_sec=timeout_sec,
                    max_retries=max_retries,
                )

                node_exec.retry_count = retries_used
                in_tok = result.usage.input_tokens
                out_tok = result.usage.output_tokens
                provider_usd, credits_est = calculate_model_cost(
                    spec, in_tok, out_tok, is_mock=result.is_mock
                )
                credits_billed = credits_est

                existing_node_usage = db.scalar(
                    select(UsageRecordRow).where(
                        UsageRecordRow.user_id == exec_row.user_id,
                        UsageRecordRow.source_type == "workflow_node",
                        UsageRecordRow.source_id == node_exec.id,
                    )
                )
                if existing_node_usage is None:
                    record_usage(
                        db,
                        user_id=exec_row.user_id,
                        source_type="workflow_node",
                        source_id=node_exec.id,
                        provider_key=spec.provider_key if not result.is_mock else "mock",
                        model_id=spec.model_id,
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                        estimated_provider_cost_usd=provider_usd,
                        estimated_credits=credits_est,
                        credits_charged=credits_billed,
                        workflow_execution_id=execution_id,
                        node_key=node_key,
                        is_finalized=True,
                    )
                    if in_tok:
                        exec_row.total_tokens_in += in_tok
                    if out_tok:
                        exec_row.total_tokens_out += out_tok
                    exec_row.total_credits += credits_billed

                node_exec.tokens_in = in_tok
                node_exec.tokens_out = out_tok
                node_exec.estimated_credits = credits_est

                parsed_json = parse_json_payload(result.text) if output_format == "json" or result.text.strip().startswith("{") else None
                output_obj = {
                    "output": result.text,
                    "text": result.text,
                    "json": parsed_json,
                    "model": spec.model_id,
                    "provider": spec.provider_key,
                    "is_mock": result.is_mock,
                    "iteration": iteration,
                }
                if isinstance(parsed_json, dict):
                    for k, v in parsed_json.items():
                        output_obj.setdefault(k, v)
                context[node_key] = output_obj
                node_exec.output_data = output_obj

            elif node.node_type == WorkflowNodeType.CONDITIONAL:
                rule = {
                    "field": node.config.get("field") or "",
                    "operator": node.config.get("operator") or "equals",
                    "value": node.config.get("value"),
                    "case_sensitive": bool(node.config.get("case_sensitive", False)),
                }
                passed = evaluate_condition(rule, context)
                max_iter = min(
                    int(node.config.get("max_iterations", 2)),
                    settings.workflow_max_iterations,
                )
                true_edges = [e for e in outgoing.get(node_key, []) if _is_branch_edge(e, True)]
                false_edges = [e for e in outgoing.get(node_key, []) if _is_branch_edge(e, False)]

                if passed:
                    next_edges = true_edges or outgoing.get(node_key, [])
                    branch_taken = "true"
                else:
                    current_loops = loop_counts.get(node_key, 0)
                    if current_loops < max_iter:
                        loop_counts[node_key] = current_loops + 1
                        next_edges = false_edges
                        branch_taken = "false"
                    else:
                        on_max = str(node.config.get("on_max_iterations") or "fail")
                        if on_max == "proceed":
                            next_edges = true_edges
                            branch_taken = "max_iterations_proceed"
                        else:
                            raise ValueError(
                                f"Conditional '{node.name}' exceeded maximum feedback iterations ({max_iter})."
                            )

                output_obj = {
                    "passed": passed,
                    "branch": branch_taken,
                    "loop_count": loop_counts.get(node_key, 0),
                    "output": f"Condition evaluated to {passed} -> branch '{branch_taken}'.",
                }
                context[node_key] = output_obj
                node_exec.output_data = output_obj

            elif node.node_type == WorkflowNodeType.ROUTER:
                routes = node.config.get("routes") or []
                matched_handle: str | None = None
                for r in routes:
                    if evaluate_condition(r, context):
                        matched_handle = str(r.get("handle") or r.get("label") or "")
                        break
                if matched_handle:
                    next_edges = [
                        e for e in outgoing.get(node_key, [])
                        if (e.source_handle or e.label) == matched_handle
                    ]
                else:
                    next_edges = [
                        e for e in outgoing.get(node_key, [])
                        if (e.source_handle or e.label) in {"default", None, ""}
                    ]
                output_obj = {
                    "selected_route": matched_handle or "default",
                    "output": f"Routed to '{matched_handle or 'default'}'.",
                }
                context[node_key] = output_obj
                node_exec.output_data = output_obj

            elif node.node_type == WorkflowNodeType.HUMAN_APPROVAL:
                if resume_decision and resume_decision.get("node_key") in {None, node_key}:
                    decision_val = str(resume_decision.get("decision") or "approved")
                    feedback_val = str(resume_decision.get("feedback") or "")
                    approved = decision_val == "approved"
                    output_obj = {
                        "decision": decision_val,
                        "approved": approved,
                        "feedback": feedback_val,
                        "output": feedback_val or f"Human approval: {decision_val}.",
                    }
                    context[node_key] = output_obj
                    node_exec.output_data = output_obj
                    branch_edges = [
                        e for e in outgoing.get(node_key, [])
                        if _is_branch_edge(e, approved)
                    ]
                    next_edges = branch_edges or outgoing.get(node_key, [])
                    resume_decision = None
                else:
                    # Pause execution and persist checkpoint state.
                    preview = ""
                    for edge in incoming.get(node_key, []):
                        src_val = context.get(edge.source_node_key)
                        if isinstance(src_val, dict) and src_val.get("output"):
                            preview = str(src_val["output"])
                            break
                    node_exec.status = "waiting_for_approval"
                    node_exec.output_data = {"awaiting_review": preview}
                    exec_row.status = "waiting_for_approval"
                    exec_row.paused_node_key = node_key
                    exec_row.checkpoint_state = {
                        "context": context,
                        "loop_counts": loop_counts,
                        "visit_counts": visit_counts,
                        "queue": list(queue),
                    }
                    db.commit()
                    _log(
                        db,
                        execution_id,
                        f"Paused at human approval gate '{node.name}'.",
                        node_execution_id=node_exec.id,
                        node_key=node_key,
                    )
                    return exec_row

            elif node.node_type == WorkflowNodeType.TOOL:
                tool_name = str(node.config.get("tool_name") or "calculator")
                raw_arg = str(node.config.get("tool_input") or "")
                rendered_arg = render_template(raw_arg, context) if raw_arg else ""
                if not rendered_arg and incoming.get(node_key):
                    src = incoming[node_key][0].source_node_key
                    rendered_arg = str((context.get(src) or {}).get("output") or "")
                tool_result = await execute_tool(tool_name, rendered_arg)
                context[node_key] = tool_result
                node_exec.output_data = tool_result

            elif node.node_type == WorkflowNodeType.UTILITY:
                util_out = _run_utility(node, incoming.get(node_key, []), context)
                context[node_key] = util_out
                node_exec.output_data = util_out

            elif node.node_type == WorkflowNodeType.OUTPUT:
                template = str(node.config.get("output_template") or "").strip()
                if template:
                    final_text = render_template(template, context)
                else:
                    parts: list[str] = []
                    for edge in incoming.get(node_key, []):
                        src_val = context.get(edge.source_node_key)
                        if isinstance(src_val, dict) and src_val.get("output"):
                            parts.append(str(src_val["output"]))
                    final_text = "\n\n".join(parts)
                output_obj = {
                    "output": final_text,
                    "text": final_text,
                    "summary": {
                        k: v.get("output") if isinstance(v, dict) else v
                        for k, v in context.items()
                        if k != node_key
                    },
                }
                context[node_key] = output_obj
                node_exec.output_data = output_obj
                exec_row.output_payload = output_obj

            node_exec.status = "completed"
            node_exec.duration_ms = int((perf_counter() - node_started) * 1000)
            node_exec.finished_at = _utcnow()
            db.commit()
            _log(
                db,
                execution_id,
                f"Completed '{node.name}' in {node_exec.duration_ms} ms.",
                node_execution_id=node_exec.id,
                node_key=node_key,
            )

            for edge in next_edges:
                if edge.target_node_key not in queue:
                    queue.append(edge.target_node_key)

        _finalize_pending_as_skipped(db, execution_id)
        reservation = _load_wf_reservation(db, exec_row.user_id, execution_id)
        if exec_row.total_credits > 0 or reservation.reserved_amount > 0:
            exec_row.total_credits = settle_reservation(
                db,
                exec_row.user_id,
                reservation=reservation,
                actual_credits=exec_row.total_credits,
                reference_type="workflow_execution",
                reference_id=execution_id,
                idempotency_key=f"settle:wf:{execution_id}",
                description=f"Settle workflow execution '{execution_id[:8]}'",
            )
        exec_row.status = "completed"
        exec_row.finished_at = _utcnow()
        exec_row.duration_ms = int((perf_counter() - total_started) * 1000)
        db.commit()
        _log(db, execution_id, f"Workflow completed in {exec_row.duration_ms} ms.")
        return exec_row

    except Exception as exc:
        if isinstance(exc, (ProviderError, ValueError, TimeoutError)):
            err_msg = str(exc) or "Workflow execution failed."
        else:
            logger.exception("Unexpected internal error in workflow execution %s", execution_id)
            err_msg = "Workflow execution encountered an internal error."
        for running_node in db.scalars(
            select(NodeExecutionRow).where(
                NodeExecutionRow.workflow_execution_id == execution_id,
                NodeExecutionRow.status == "running",
            )
        ).all():
            running_node.status = "failed"
            running_node.error = err_msg
            running_node.finished_at = _utcnow()
        _finalize_pending_as_skipped(db, execution_id)
        reservation = _load_wf_reservation(db, exec_row.user_id, execution_id)
        if exec_row.total_credits > 0:
            exec_row.total_credits = settle_reservation(
                db,
                exec_row.user_id,
                reservation=reservation,
                actual_credits=exec_row.total_credits,
                reference_type="workflow_execution",
                reference_id=execution_id,
                idempotency_key=f"settle:wf:{execution_id}",
                description="Partial settlement for completed workflow nodes before failure",
            )
        else:
            release_reservation(
                db,
                exec_row.user_id,
                reservation=reservation,
                reference_type="workflow_execution",
                reference_id=execution_id,
                idempotency_key=f"refund:wf:{execution_id}",
                description="Full credit refund for failed workflow execution",
            )
        exec_row.status = "failed"
        exec_row.error = err_msg
        exec_row.finished_at = _utcnow()
        exec_row.duration_ms = int((perf_counter() - total_started) * 1000)
        db.commit()
        _log(db, execution_id, f"Workflow failed: {err_msg}", level="error")
        return exec_row


async def _execute_agent_with_retries(
    *,
    db: Session,
    user_id: str | None = None,
    execution_id: str,
    node_exec: NodeExecutionRow,
    spec: ModelSpec,
    prompt: str,
    system_prompt: str,
    temperature: float,
    max_tokens: int,
    timeout_sec: float,
    max_retries: int,
):
    last_exc: Exception | None = None
    retries_used = 0
    for attempt in range(max_retries + 1):
        try:
            if user_id and has_active_user_provider(db, user_id, spec.provider_key):
                adapter, _ = get_adapter_for_user(db, user_id, spec.provider_key)
            else:
                adapter = get_adapter(spec.provider_key)
            req = CompletionRequest(
                prompt=prompt,
                model_id=spec.model_id,
                capability_name=spec.name,
                system_prompt=system_prompt,
                temperature=temperature,
                max_output_tokens=max_tokens,
            )
            async with asyncio.timeout(min(timeout_sec, 120.0)):
                result = await adapter.complete(req)
            return result, retries_used
        except (ProviderError, TimeoutError) as exc:
            last_exc = exc
            if attempt < max_retries:
                retries_used += 1
                _log(
                    db,
                    execution_id,
                    f"Retrying '{node_exec.node_name}' (attempt {attempt + 2}/{max_retries + 1}) after error: {exc}",
                    level="warn",
                    node_execution_id=node_exec.id,
                    node_key=node_exec.node_key,
                )
            else:
                raise ProviderError(str(exc)) from exc
    raise ProviderError(str(last_exc or "Agent execution failed."))


def _run_utility(
    node: WorkflowNodeSpec,
    incoming_edges: list[WorkflowEdgeSpec],
    context: dict[str, Any],
) -> dict[str, Any]:
    op = str(node.config.get("operation") or "merge_outputs")
    if op == "merge_outputs":
        merged = []
        for edge in incoming_edges:
            val = context.get(edge.source_node_key)
            if isinstance(val, dict) and val.get("output"):
                merged.append(f"## {edge.source_node_key}\n{val['output']}")
        out = "\n\n".join(merged)
        return {"output": out, "text": out}

    if op == "format_template":
        tpl = str(node.config.get("template") or "")
        out = render_template(tpl, context)
        return {"output": out, "text": out}

    if op == "extract_json":
        source_key = str(node.config.get("source_node") or (incoming_edges[0].source_node_key if incoming_edges else ""))
        src = context.get(source_key) or {}
        raw = src.get("output") or ""
        parsed = parse_json_payload(str(raw))
        return {"output": json.dumps(parsed or {}, indent=2), "json": parsed or {}}

    if op == "text_transform":
        mode = str(node.config.get("transform") or "strip")
        source_key = str(node.config.get("source_node") or (incoming_edges[0].source_node_key if incoming_edges else ""))
        raw = str((context.get(source_key) or {}).get("output") or "")
        if mode == "upper":
            out = raw.upper()
        elif mode == "lower":
            out = raw.lower()
        else:
            out = raw.strip()
        return {"output": out, "text": out}

    return {"output": ""}


def _is_branch_edge(edge: WorkflowEdgeSpec, want_true: bool) -> bool:
    handle = (edge.source_handle or edge.label or "").strip().lower()
    if want_true:
        return handle in {"true", "approved", "pass", "yes"}
    return handle in {"false", "rejected", "fail", "revise", "no"}


def _acquire_node_execution(
    db: Session, execution_id: str, node: WorkflowNodeSpec, iteration: int
) -> NodeExecutionRow:
    if iteration == 1:
        existing = db.scalar(
            select(NodeExecutionRow).where(
                NodeExecutionRow.workflow_execution_id == execution_id,
                NodeExecutionRow.node_key == node.node_key,
                NodeExecutionRow.iteration == 1,
            )
        )
        if existing is not None:
            return existing
    row = NodeExecutionRow(
        id=str(uuid4()),
        workflow_execution_id=execution_id,
        node_key=node.node_key,
        node_type=node.node_type.value,
        node_name=node.name,
        iteration=iteration,
        status="pending",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _finalize_pending_as_skipped(db: Session, execution_id: str) -> None:
    pending = db.scalars(
        select(NodeExecutionRow).where(
            NodeExecutionRow.workflow_execution_id == execution_id,
            NodeExecutionRow.status == "pending",
        )
    ).all()
    for item in pending:
        item.status = "skipped"
        item.finished_at = _utcnow()
