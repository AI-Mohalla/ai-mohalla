"""Developer Mode workflow CRUD, versioning, template import, execution, and SSE streaming."""
import asyncio
import json
from datetime import datetime, timezone
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.api.auth import current_user, trusted_write
from app.api.records import owned, timestamp
from app.billing.credits import InsufficientCreditsError, release_reservation
from app.billing.service import PlanLimitError, enforce_plan_workflow_limits, ensure_user_billing
from app.persistence import database as persistence
from app.persistence.database import get_session
from app.persistence.models import (
    ExecutionLogRow,
    NodeExecutionRow,
    UserRow,
    WorkflowEdgeRow,
    WorkflowExecutionRow,
    WorkflowNodeRow,
    WorkflowRow,
    WorkflowTemplateRow,
    WorkflowVersionRow,
)
from app.registry.models_catalog import models_for_user, models_from_rows
from app.workflows.engine import create_workflow_execution, run_workflow_execution
from app.workflows.schemas import WorkflowGraph, WorkflowValidationResult
from app.workflows.templates import _derive_metadata_from_graph, persist_graph_version, seed_workflow_templates
from app.workflows.validator import validate_workflow_graph

workflows_router = APIRouter(tags=["Workflows & Execution Engine"])

_ACTIVE_TASKS: set[asyncio.Task[Any]] = set()


class WorkflowCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    description: str = Field(default="", max_length=4000)
    graph: WorkflowGraph


class WorkflowUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    description: str = Field(default="", max_length=4000)
    graph: WorkflowGraph


class WorkflowExecuteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input_payload: dict[str, Any] = Field(default_factory=dict)
    run_async: bool = True


class ApprovalDecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approved", "rejected"]
    feedback: str = Field(default="", max_length=4000)
    run_async: bool = True


class SaveTemplateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)] | None = None
    description: str | None = Field(default=None, max_length=4000)
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)] = "Custom"
    use_case: str = Field(default="", max_length=2000)
    complexity: Literal["low", "medium", "high"] = "medium"
    expected_output: str = Field(default="", max_length=2000)


class WorkflowRerunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input_payload: dict[str, Any] | None = None
    run_async: bool = True


def _template_detail(db: Session, tpl: WorkflowTemplateRow) -> dict[str, Any]:
    models_by_id = {m.id: m for m in models_for_user(db, tpl.owner_user_id)}
    graph = WorkflowGraph.model_validate(tpl.graph_json)
    validation = validate_workflow_graph(graph, models_by_id)
    return {
        "id": tpl.id,
        "slug": tpl.slug,
        "template_slug": tpl.slug,
        "owner_user_id": tpl.owner_user_id,
        "name": tpl.name,
        "description": tpl.description,
        "category": tpl.category,
        "use_case": tpl.use_case,
        "complexity": tpl.complexity,
        "version": tpl.version,
        "visibility": tpl.visibility,
        "required_inputs": list(tpl.required_inputs),
        "recommended_models": list(tpl.recommended_models),
        "expected_output": tpl.expected_output,
        "node_count": len(graph.nodes),
        "graph": graph.model_dump(mode="json"),
        "validation": validation.model_dump(mode="json"),
        "created_at": timestamp(tpl.created_at),
        "updated_at": timestamp(tpl.updated_at),
    }


def _workflow_summary(db: Session, row: WorkflowRow) -> dict[str, Any]:
    version = db.get(WorkflowVersionRow, row.current_version_id) if row.current_version_id else None
    node_count = len((version.graph_json or {}).get("nodes", [])) if version else 0
    return {
        "id": row.id,
        "name": row.name,
        "description": row.description,
        "current_version_id": row.current_version_id,
        "version_number": version.version_number if version else 1,
        "node_count": node_count,
        "is_template": row.is_template,
        "template_slug": row.template_slug,
        "created_at": timestamp(row.created_at),
        "updated_at": timestamp(row.updated_at),
    }


def _workflow_detail(db: Session, row: WorkflowRow) -> dict[str, Any]:
    version = db.get(WorkflowVersionRow, row.current_version_id) if row.current_version_id else None
    versions = db.scalars(
        select(WorkflowVersionRow)
        .where(WorkflowVersionRow.workflow_id == row.id)
        .order_by(WorkflowVersionRow.version_number.desc())
    ).all()
    models_by_id = {m.id: m for m in models_for_user(db, row.user_id)}
    graph = WorkflowGraph.model_validate(version.graph_json) if version else WorkflowGraph()
    validation = validate_workflow_graph(graph, models_by_id) if graph.nodes else WorkflowValidationResult(valid=False)
    return {
        **_workflow_summary(db, row),
        "graph": graph.model_dump(mode="json"),
        "validation": validation.model_dump(mode="json"),
        "versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "created_at": timestamp(v.created_at),
            }
            for v in versions
        ],
    }


def _execution_detail(db: Session, row: WorkflowExecutionRow) -> dict[str, Any]:
    nodes = db.scalars(
        select(NodeExecutionRow)
        .where(NodeExecutionRow.workflow_execution_id == row.id)
        .order_by(NodeExecutionRow.iteration.asc(), NodeExecutionRow.started_at.asc(), NodeExecutionRow.node_key.asc())
    ).all()
    logs = db.scalars(
        select(ExecutionLogRow)
        .where(ExecutionLogRow.workflow_execution_id == row.id)
        .order_by(ExecutionLogRow.created_at.asc())
    ).all()
    wf = db.get(WorkflowRow, row.workflow_id)
    version = db.get(WorkflowVersionRow, row.version_id)
    return {
        "id": row.id,
        "workflow_id": row.workflow_id,
        "workflow_name": wf.name if wf else "Workflow",
        "version_id": row.version_id,
        "version_number": version.version_number if version else 1,
        "graph": version.graph_json if version else None,
        "status": row.status,
        "input_payload": row.input_payload,
        "output_payload": row.output_payload,
        "error": row.error,
        "cancel_requested": row.cancel_requested,
        "paused_node_key": row.paused_node_key,
        "estimated_credits": row.estimated_credits,
        "total_tokens_in": row.total_tokens_in,
        "total_tokens_out": row.total_tokens_out,
        "total_credits": row.total_credits,
        "duration_ms": row.duration_ms,
        "started_at": timestamp(row.started_at),
        "finished_at": timestamp(row.finished_at),
        "created_at": timestamp(row.created_at),
        "node_executions": [
            {
                "id": n.id,
                "node_key": n.node_key,
                "node_type": n.node_type,
                "node_name": n.node_name,
                "iteration": n.iteration,
                "status": n.status,
                "model_used": n.model_used,
                "provider_key": n.provider_key,
                "input_data": n.input_data,
                "output_data": n.output_data,
                "error": n.error,
                "tokens_in": n.tokens_in,
                "tokens_out": n.tokens_out,
                "estimated_credits": n.estimated_credits,
                "duration_ms": n.duration_ms,
                "retry_count": n.retry_count,
                "started_at": timestamp(n.started_at),
                "finished_at": timestamp(n.finished_at),
            }
            for n in nodes
        ],
        "logs": [
            {
                "id": entry.id,
                "node_execution_id": entry.node_execution_id,
                "node_key": entry.node_key,
                "level": entry.level,
                "message": entry.message,
                "details": entry.details,
                "created_at": timestamp(entry.created_at),
            }
            for entry in logs
        ],
    }


def _enforce_plan_limits(db: Session, user_id: str, graph: WorkflowGraph) -> None:
    try:
        enforce_plan_workflow_limits(db, user_id, len(graph.nodes), check_execution=False)
    except PlanLimitError as exc:
        raise HTTPException(403, str(exc)) from exc


async def _execute_in_background(
    execution_id: str,
    resume_decision: dict[str, Any] | None = None,
) -> None:
    with persistence.SessionLocal() as bg_db:
        await run_workflow_execution(bg_db, execution_id, resume_decision=resume_decision)


def _spawn_background(coro: Any) -> None:
    task = asyncio.create_task(coro)
    _ACTIVE_TASKS.add(task)
    task.add_done_callback(_ACTIVE_TASKS.discard)


@workflows_router.get("/v1/workflows/templates")
def list_templates(
    category: str | None = None,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> list[dict[str, Any]]:
    seed_workflow_templates(db)
    query = select(WorkflowTemplateRow).where(
        WorkflowTemplateRow.is_active == True,  # noqa: E712
        or_(
            WorkflowTemplateRow.visibility == "system",
            WorkflowTemplateRow.owner_user_id == user.id,
        ),
    )
    if category and category.lower() != "all":
        query = query.where(WorkflowTemplateRow.category == category)
    rows = db.scalars(
        query.order_by(WorkflowTemplateRow.visibility.desc(), WorkflowTemplateRow.created_at.asc())
    ).all()
    return [_template_detail(db, r) for r in rows]


@workflows_router.get("/v1/workflows/templates/{slug}")
def get_template(
    slug: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    seed_workflow_templates(db)
    tpl = db.scalar(
        select(WorkflowTemplateRow).where(
            WorkflowTemplateRow.slug == slug,
            WorkflowTemplateRow.is_active == True,  # noqa: E712
            or_(
                WorkflowTemplateRow.visibility == "system",
                WorkflowTemplateRow.owner_user_id == user.id,
            ),
        )
    )
    if tpl is None:
        raise HTTPException(404, "Template not found.")
    return _template_detail(db, tpl)


@workflows_router.post(
    "/v1/workflows/templates/{slug}/import",
    status_code=201,
    dependencies=[Depends(trusted_write)],
)
def import_template(
    slug: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    seed_workflow_templates(db)
    template = db.scalar(
        select(WorkflowTemplateRow).where(
            WorkflowTemplateRow.slug == slug,
            WorkflowTemplateRow.is_active == True,  # noqa: E712
            or_(
                WorkflowTemplateRow.visibility == "system",
                WorkflowTemplateRow.owner_user_id == user.id,
            ),
        )
    )
    if template is None:
        raise HTTPException(404, "Template not found.")

    now = datetime.now(timezone.utc)
    wf = WorkflowRow(
        id=str(uuid4()),
        user_id=user.id,
        name=template.name,
        description=template.description,
        is_template=False,
        created_at=now,
        updated_at=now,
    )
    db.add(wf)
    db.flush()
    ver = persist_graph_version(db, wf.id, 1, dict(template.graph_json))
    wf.current_version_id = ver.id
    db.commit()
    db.refresh(wf)
    return _workflow_detail(db, wf)


@workflows_router.post(
    "/v1/workflows/{workflow_id}/save-template",
    status_code=201,
    dependencies=[Depends(trusted_write)],
)
def save_workflow_as_template(
    workflow_id: str,
    body: SaveTemplateIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    wf = owned(db, WorkflowRow, workflow_id, user.id)
    version = db.get(WorkflowVersionRow, wf.current_version_id) if wf.current_version_id else None
    if version is None:
        raise HTTPException(404, "Workflow version not found.")

    graph_dict = dict(version.graph_json)
    req_inputs, rec_models = _derive_metadata_from_graph(graph_dict)
    now = datetime.now(timezone.utc)
    slug = f"user-{uuid4().hex[:12]}"
    tpl = WorkflowTemplateRow(
        id=str(uuid4()),
        slug=slug,
        owner_user_id=user.id,
        name=body.name or wf.name,
        description=body.description if body.description is not None else wf.description,
        category=body.category,
        use_case=body.use_case or wf.description or "Custom saved workflow template.",
        complexity=body.complexity,
        version=1,
        visibility="private",
        required_inputs=req_inputs,
        recommended_models=rec_models,
        expected_output=body.expected_output or "Workflow output generated by custom agent pipeline.",
        graph_json=graph_dict,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return _template_detail(db, tpl)


@workflows_router.post("/v1/workflows/validate", dependencies=[Depends(trusted_write)])
def validate_draft(
    graph: WorkflowGraph,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> WorkflowValidationResult:
    models_by_id = {m.id: m for m in models_for_user(db, user.id)}
    return validate_workflow_graph(graph, models_by_id)


@workflows_router.get("/v1/workflows")
def list_workflows(
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(WorkflowRow)
        .where(WorkflowRow.user_id == user.id, WorkflowRow.is_template == False)  # noqa: E712
        .order_by(WorkflowRow.updated_at.desc(), WorkflowRow.created_at.desc())
    ).all()
    return [_workflow_summary(db, r) for r in rows]


@workflows_router.post("/v1/workflows", status_code=201, dependencies=[Depends(trusted_write)])
def create_workflow(
    body: WorkflowCreateIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    _enforce_plan_limits(db, user.id, body.graph)
    models_by_id = {m.id: m for m in models_for_user(db, user.id)}
    validation = validate_workflow_graph(body.graph, models_by_id)
    if not validation.valid:
        raise HTTPException(
            422,
            {"message": "Workflow validation failed.", "issues": [i.model_dump() for i in validation.issues]},
        )

    now = datetime.now(timezone.utc)
    wf = WorkflowRow(
        id=str(uuid4()),
        user_id=user.id,
        name=body.name,
        description=body.description,
        is_template=False,
        created_at=now,
        updated_at=now,
    )
    db.add(wf)
    db.flush()
    ver = persist_graph_version(db, wf.id, 1, body.graph.model_dump(mode="json"))
    wf.current_version_id = ver.id
    db.commit()
    db.refresh(wf)
    return _workflow_detail(db, wf)


@workflows_router.get("/v1/workflows/{workflow_id}")
def get_workflow(
    workflow_id: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    row = owned(db, WorkflowRow, workflow_id, user.id)
    return _workflow_detail(db, row)


@workflows_router.put("/v1/workflows/{workflow_id}", dependencies=[Depends(trusted_write)])
def update_workflow(
    workflow_id: str,
    body: WorkflowUpdateIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    row = owned(db, WorkflowRow, workflow_id, user.id)
    _enforce_plan_limits(db, user.id, body.graph)
    models_by_id = {m.id: m for m in models_for_user(db, user.id)}
    validation = validate_workflow_graph(body.graph, models_by_id)
    if not validation.valid:
        raise HTTPException(
            422,
            {"message": "Workflow validation failed.", "issues": [i.model_dump() for i in validation.issues]},
        )

    max_ver = db.scalar(
        select(func.max(WorkflowVersionRow.version_number)).where(
            WorkflowVersionRow.workflow_id == row.id
        )
    ) or 0
    ver = persist_graph_version(db, row.id, max_ver + 1, body.graph.model_dump(mode="json"))
    row.name = body.name
    row.description = body.description
    row.current_version_id = ver.id
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return _workflow_detail(db, row)


@workflows_router.post(
    "/v1/workflows/{workflow_id}/duplicate",
    status_code=201,
    dependencies=[Depends(trusted_write)],
)
def duplicate_workflow(
    workflow_id: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    source = owned(db, WorkflowRow, workflow_id, user.id)
    source_ver = db.get(WorkflowVersionRow, source.current_version_id)
    if source_ver is None:
        raise HTTPException(404, "Workflow version not found.")

    now = datetime.now(timezone.utc)
    clone = WorkflowRow(
        id=str(uuid4()),
        user_id=user.id,
        name=f"{source.name} (Copy)",
        description=source.description,
        is_template=False,
        created_at=now,
        updated_at=now,
    )
    db.add(clone)
    db.flush()
    ver = persist_graph_version(db, clone.id, 1, dict(source_ver.graph_json))
    clone.current_version_id = ver.id
    db.commit()
    db.refresh(clone)
    return _workflow_detail(db, clone)


@workflows_router.delete("/v1/workflows/{workflow_id}", status_code=204, dependencies=[Depends(trusted_write)])
def delete_workflow(
    workflow_id: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> None:
    row = owned(db, WorkflowRow, workflow_id, user.id)
    exec_ids = list(
        db.scalars(select(WorkflowExecutionRow.id).where(WorkflowExecutionRow.workflow_id == row.id)).all()
    )
    if exec_ids:
        db.execute(delete(ExecutionLogRow).where(ExecutionLogRow.workflow_execution_id.in_(exec_ids)))
        db.execute(delete(NodeExecutionRow).where(NodeExecutionRow.workflow_execution_id.in_(exec_ids)))
        db.execute(delete(WorkflowExecutionRow).where(WorkflowExecutionRow.id.in_(exec_ids)))
    ver_ids = list(
        db.scalars(select(WorkflowVersionRow.id).where(WorkflowVersionRow.workflow_id == row.id)).all()
    )
    if ver_ids:
        db.execute(delete(WorkflowEdgeRow).where(WorkflowEdgeRow.version_id.in_(ver_ids)))
        db.execute(delete(WorkflowNodeRow).where(WorkflowNodeRow.version_id.in_(ver_ids)))
        db.execute(delete(WorkflowVersionRow).where(WorkflowVersionRow.id.in_(ver_ids)))
    db.delete(row)
    db.commit()


@workflows_router.post(
    "/v1/workflows/{workflow_id}/execute",
    status_code=202,
    dependencies=[Depends(trusted_write)],
)
async def execute_workflow(
    workflow_id: str,
    body: WorkflowExecuteIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    wf = owned(db, WorkflowRow, workflow_id, user.id)
    version = db.get(WorkflowVersionRow, wf.current_version_id) if wf.current_version_id else None
    if version is None:
        raise HTTPException(404, "Workflow version not found.")

    graph = WorkflowGraph.model_validate(version.graph_json)
    _enforce_plan_limits(db, user.id, graph)

    try:
        exec_row = create_workflow_execution(
            db,
            workflow=wf,
            version=version,
            user_id=user.id,
            input_payload=body.input_payload,
        )
    except PlanLimitError as exc:
        raise HTTPException(403, str(exc)) from exc
    except InsufficientCreditsError as exc:
        raise HTTPException(402, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    if body.run_async:
        _spawn_background(_execute_in_background(exec_row.id))
        return _execution_detail(db, exec_row)

    await run_workflow_execution(db, exec_row.id)
    db.refresh(exec_row)
    return _execution_detail(db, exec_row)


@workflows_router.get("/v1/workflows/{workflow_id}/executions")
def list_workflow_executions(
    workflow_id: str,
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> list[dict[str, Any]]:
    owned(db, WorkflowRow, workflow_id, user.id)
    rows = db.scalars(
        select(WorkflowExecutionRow)
        .where(
            WorkflowExecutionRow.workflow_id == workflow_id,
            WorkflowExecutionRow.user_id == user.id,
        )
        .order_by(WorkflowExecutionRow.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": r.id,
            "workflow_id": r.workflow_id,
            "status": r.status,
            "estimated_credits": r.estimated_credits,
            "total_credits": r.total_credits,
            "duration_ms": r.duration_ms,
            "created_at": timestamp(r.created_at),
        }
        for r in rows
    ]


@workflows_router.get("/v1/workflow-executions/{execution_id}")
def get_execution(
    execution_id: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    row = owned(db, WorkflowExecutionRow, execution_id, user.id)
    return _execution_detail(db, row)


@workflows_router.post(
    "/v1/workflow-executions/{execution_id}/rerun",
    status_code=202,
    dependencies=[Depends(trusted_write)],
)
async def rerun_execution(
    execution_id: str,
    body: WorkflowRerunIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    prev = owned(db, WorkflowExecutionRow, execution_id, user.id)
    wf = owned(db, WorkflowRow, prev.workflow_id, user.id)
    version = db.get(WorkflowVersionRow, prev.version_id)
    if version is None:
        raise HTTPException(404, "Executed workflow version no longer exists.")

    payload = body.input_payload if body.input_payload is not None else dict(prev.input_payload or {})
    try:
        exec_row = create_workflow_execution(
            db,
            workflow=wf,
            version=version,
            user_id=user.id,
            input_payload=payload,
        )
    except PlanLimitError as exc:
        raise HTTPException(403, str(exc)) from exc
    except InsufficientCreditsError as exc:
        raise HTTPException(402, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    if body.run_async:
        _spawn_background(_execute_in_background(exec_row.id))
        return _execution_detail(db, exec_row)

    await run_workflow_execution(db, exec_row.id)
    db.refresh(exec_row)
    return _execution_detail(db, exec_row)


@workflows_router.get("/v1/workflow-executions/{execution_id}/events")
async def stream_execution_events(
    execution_id: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
):
    owned(db, WorkflowExecutionRow, execution_id, user.id)

    async def event_stream():
        last_fingerprint = ""
        for _ in range(180):
            with persistence.SessionLocal() as poll_db:
                row = poll_db.scalar(
                    select(WorkflowExecutionRow).where(
                        WorkflowExecutionRow.id == execution_id,
                        WorkflowExecutionRow.user_id == user.id,
                    )
                )
                if row is None:
                    break
                payload = _execution_detail(poll_db, row)
            encoded = json.dumps(payload, default=str)
            if encoded != last_fingerprint:
                last_fingerprint = encoded
                yield f"event: snapshot\ndata: {encoded}\n\n"
            if payload["status"] in {"completed", "failed", "cancelled", "waiting_for_approval"}:
                yield f"event: done\ndata: {encoded}\n\n"
                break
            await asyncio.sleep(0.25)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@workflows_router.post(
    "/v1/workflow-executions/{execution_id}/cancel",
    dependencies=[Depends(trusted_write)],
)
def cancel_execution(
    execution_id: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    row = owned(db, WorkflowExecutionRow, execution_id, user.id)
    row.cancel_requested = True
    if row.status in {"pending", "waiting_for_approval"}:
        from app.workflows.engine import _load_wf_reservation

        row.status = "cancelled"
        row.finished_at = datetime.now(timezone.utc)
        for pending_node in db.scalars(
            select(NodeExecutionRow).where(
                NodeExecutionRow.workflow_execution_id == row.id,
                NodeExecutionRow.status.in_(["pending", "waiting_for_approval"]),
            )
        ).all():
            pending_node.status = "skipped"
            pending_node.finished_at = datetime.now(timezone.utc)
        db.commit()
        reservation = _load_wf_reservation(db, user.id, row.id)
        release_reservation(
            db,
            user.id,
            reservation=reservation,
            reference_type="workflow_execution",
            reference_id=row.id,
            idempotency_key=f"refund:wf:{row.id}",
            description="Release credit reservation after cancellation",
        )
    else:
        db.commit()
    db.refresh(row)
    return _execution_detail(db, row)


@workflows_router.post(
    "/v1/workflow-executions/{execution_id}/approve",
    dependencies=[Depends(trusted_write)],
)
async def approve_execution(
    execution_id: str,
    body: ApprovalDecisionIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    row = owned(db, WorkflowExecutionRow, execution_id, user.id)
    if row.status != "waiting_for_approval":
        raise HTTPException(409, "Workflow execution is not waiting for human approval.")

    decision_payload = {
        "node_key": row.paused_node_key,
        "decision": body.decision,
        "feedback": body.feedback,
    }
    if body.run_async:
        _spawn_background(_execute_in_background(row.id, resume_decision=decision_payload))
        return _execution_detail(db, row)

    await run_workflow_execution(db, row.id, resume_decision=decision_payload)
    db.refresh(row)
    return _execution_detail(db, row)
