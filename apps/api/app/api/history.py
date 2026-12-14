"""Unified execution history across Chat Mode, Developer Mode workflows, Single Runs, and Labs."""
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.api.records import owned, timestamp
from app.persistence.database import get_session
from app.persistence.models import (
    ChatMessageRow,
    ChatSessionRow,
    ExecutionRow,
    ExperimentRow,
    NodeExecutionRow,
    RunRow,
    UsageRecordRow,
    UserRow,
    WorkflowExecutionRow,
    WorkflowRow,
)

history_router = APIRouter(prefix="/v1/history", tags=["Execution History"])


def _parse_date(val: str | None) -> datetime | None:
    if not val:
        return None
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


@history_router.get("")
def unified_history(
    kind: str = Query("all"),
    status: str = Query("all"),
    q: str = Query(""),
    workflow_name: str = Query(""),
    model: str = Query(""),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    items: list[dict[str, Any]] = []

    if kind in {"all", "chat_execution", "chat_session"}:
        sessions = db.scalars(
            select(ChatSessionRow).where(ChatSessionRow.user_id == user.id)
        ).all()
        sessions_by_id = {s.id: s for s in sessions}
        all_chat_msgs = db.scalars(
            select(ChatMessageRow)
            .where(ChatMessageRow.user_id == user.id)
            .order_by(ChatMessageRow.created_at.asc(), ChatMessageRow.id.asc())
        ).all()
        msgs_by_session: dict[str, list[ChatMessageRow]] = defaultdict(list)
        for m in all_chat_msgs:
            msgs_by_session[m.session_id].append(m)

        if kind in {"all", "chat_execution"}:
            last_user_prompt: dict[str, str] = {}
            for m in all_chat_msgs:
                if m.role == "user":
                    last_user_prompt[m.session_id] = m.content
                    continue
                rd = m.routing_decision or {}
                models_used = list(dict.fromkeys(rd.get("selected_models") or []))
                sess = sessions_by_id.get(m.session_id)
                items.append(
                    {
                        "id": m.id,
                        "kind": "chat_execution",
                        "title": (last_user_prompt.get(m.session_id) or m.content or "Chat response")[:140],
                        "subtitle": sess.title if sess else "Chat Mode",
                        "status": m.status,
                        "created_at": timestamp(m.created_at),
                        "duration_ms": m.latency_ms,
                        "models_used": models_used,
                        "credits_used": m.credits_used,
                        "detail_url": f"/app/history/chat/{m.id}",
                        "session_id": m.session_id,
                        "workflow_id": None,
                    }
                )

        if kind in {"all", "chat_session"}:
            for s in sessions:
                s_msgs = [m for m in msgs_by_session.get(s.id, []) if m.role == "assistant"]
                models_used = []
                credits_sum = 0
                for m in s_msgs:
                    credits_sum += m.credits_used or 0
                    for mod in (m.routing_decision or {}).get("selected_models") or []:
                        if mod not in models_used:
                            models_used.append(mod)
                items.append(
                    {
                        "id": s.id,
                        "kind": "chat_session",
                        "title": s.title,
                        "subtitle": f"{len(s_msgs)} response(s) · Priority: {s.default_preference}",
                        "status": "succeeded" if s_msgs else "active",
                        "created_at": timestamp(s.updated_at),
                        "duration_ms": None,
                        "models_used": models_used,
                        "credits_used": credits_sum,
                        "detail_url": f"/app?session={s.id}",
                        "session_id": s.id,
                        "workflow_id": None,
                    }
                )

    if kind in {"all", "workflow_execution"}:
        workflows_by_id = {
            w.id: w
            for w in db.scalars(select(WorkflowRow).where(WorkflowRow.user_id == user.id)).all()
        }
        wf_execs = db.scalars(
            select(WorkflowExecutionRow).where(WorkflowExecutionRow.user_id == user.id)
        ).all()
        exec_ids = [ex.id for ex in wf_execs]
        nodes_by_exec: dict[str, list[NodeExecutionRow]] = defaultdict(list)
        if exec_ids:
            for ne in db.scalars(
                select(NodeExecutionRow).where(NodeExecutionRow.workflow_execution_id.in_(exec_ids))
            ).all():
                nodes_by_exec[ne.workflow_execution_id].append(ne)

        for ex in wf_execs:
            wf = workflows_by_id.get(ex.workflow_id)
            wf_title = wf.name if wf else "Workflow"
            node_rows = nodes_by_exec.get(ex.id, [])
            models_used = list(
                dict.fromkeys(n.model_used for n in node_rows if n.model_used)
            )
            prompt_preview = str((ex.input_payload or {}).get("prompt") or "").strip()
            items.append(
                {
                    "id": ex.id,
                    "kind": "workflow_execution",
                    "title": f"{wf_title}" + (f" — {prompt_preview[:80]}" if prompt_preview else ""),
                    "subtitle": wf_title,
                    "status": ex.status,
                    "created_at": timestamp(ex.created_at),
                    "duration_ms": ex.duration_ms,
                    "models_used": models_used,
                    "credits_used": ex.total_credits,
                    "detail_url": f"/app/history/workflows/{ex.id}",
                    "session_id": None,
                    "workflow_id": ex.workflow_id,
                }
            )

    if kind in {"all", "single_run"}:
        runs = db.scalars(select(RunRow).where(RunRow.user_id == user.id)).all()
        run_ids = [r.id for r in runs]
        exec_by_run: dict[str, ExecutionRow] = {}
        usage_by_run: dict[str, UsageRecordRow] = {}
        if run_ids:
            for er in db.scalars(select(ExecutionRow).where(ExecutionRow.run_id.in_(run_ids))).all():
                if er.run_id:
                    exec_by_run[er.run_id] = er
            for ur in db.scalars(
                select(UsageRecordRow).where(
                    UsageRecordRow.source_type == "run",
                    UsageRecordRow.source_id.in_(run_ids),
                )
            ).all():
                usage_by_run[ur.source_id] = ur

        for r in runs:
            exec_row = exec_by_run.get(r.id)
            model_id = ""
            if exec_row and isinstance(exec_row.configuration, dict):
                model_id = str(((exec_row.configuration.get("capability") or {}).get("model_id")) or "")
            models_used = [m for m in [model_id or r.capability_name] if m]
            usage_row = usage_by_run.get(r.id)
            items.append(
                {
                    "id": r.id,
                    "kind": "single_run",
                    "title": r.goal[:140],
                    "subtitle": f"Priority: {r.preference}",
                    "status": r.status,
                    "created_at": timestamp(r.created_at),
                    "duration_ms": r.latency_ms,
                    "models_used": models_used,
                    "credits_used": usage_row.credits_charged if usage_row else 0,
                    "detail_url": f"/app/tasks/{r.id}",
                    "session_id": None,
                    "workflow_id": None,
                }
            )

    if kind in {"all", "experiment"}:
        exps = db.scalars(select(ExperimentRow).where(ExperimentRow.user_id == user.id)).all()
        exp_ids = [e.id for e in exps]
        execs_by_exp: dict[str, list[ExecutionRow]] = defaultdict(list)
        if exp_ids:
            for er in db.scalars(
                select(ExecutionRow).where(ExecutionRow.experiment_id.in_(exp_ids))
            ).all():
                if er.experiment_id:
                    execs_by_exp[er.experiment_id].append(er)

        for exp in exps:
            exp_execs = execs_by_exp.get(exp.id, [])
            models_used = list(
                dict.fromkeys(
                    str((e.configuration.get("capability") or {}).get("model_id") or "")
                    for e in exp_execs
                    if isinstance(e.configuration, dict)
                )
            )
            models_used = [m for m in models_used if m]
            items.append(
                {
                    "id": exp.id,
                    "kind": "experiment",
                    "title": exp.goal[:140],
                    "subtitle": f"Experiment Labs ({len(exp_execs)} calls)",
                    "status": exp.status,
                    "created_at": timestamp(exp.created_at),
                    "duration_ms": None,
                    "models_used": models_used,
                    "credits_used": 0,
                    "detail_url": f"/app/labs/{exp.id}",
                    "session_id": None,
                    "workflow_id": None,
                }
            )

    q_low = q.strip().lower()
    wf_low = workflow_name.strip().lower()
    mod_low = model.strip().lower()
    dt_from = _parse_date(date_from)
    dt_to = _parse_date(date_to)

    filtered: list[dict[str, Any]] = []
    for it in items:
        if status != "all":
            if status == "succeeded" and it["status"] not in {"succeeded", "completed"}:
                continue
            elif status != "succeeded" and it["status"] != status:
                continue
        if q_low:
            hay = f"{it['title']} {it['subtitle']} {' '.join(it['models_used'])}".lower()
            if q_low not in hay:
                continue
        if wf_low and wf_low not in it["subtitle"].lower() and wf_low not in it["title"].lower():
            continue
        if mod_low and not any(mod_low in m.lower() for m in it["models_used"]):
            continue
        created_utc = _as_utc(it["created_at"])
        if dt_from and created_utc < dt_from:
            continue
        if dt_to and created_utc > dt_to:
            continue
        filtered.append(it)

    filtered.sort(key=lambda x: _as_utc(x["created_at"]), reverse=True)
    total = len(filtered)
    page_items = filtered[offset : offset + limit]

    return {
        "items": page_items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@history_router.get("/chat-executions/{message_id}")
def get_chat_execution_detail(
    message_id: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    assistant_msg = owned(db, ChatMessageRow, message_id, user.id)
    if assistant_msg.role != "assistant":
        raise HTTPException(404, "Chat execution not found.")
    session_row = owned(db, ChatSessionRow, assistant_msg.session_id, user.id)

    all_msgs = db.scalars(
        select(ChatMessageRow)
        .where(ChatMessageRow.session_id == session_row.id)
        .order_by(ChatMessageRow.created_at.asc(), ChatMessageRow.id.asc())
    ).all()

    request_prompt = ""
    for m in all_msgs:
        if m.id == assistant_msg.id:
            break
        if m.role == "user":
            request_prompt = m.content

    return {
        "id": assistant_msg.id,
        "session_id": session_row.id,
        "session_title": session_row.title,
        "request_prompt": request_prompt,
        "response": assistant_msg.content,
        "preference": assistant_msg.preference,
        "status": assistant_msg.status,
        "error": assistant_msg.error,
        "routing_decision": assistant_msg.routing_decision,
        "execution_trace": assistant_msg.execution_trace,
        "tokens_in": assistant_msg.tokens_in,
        "tokens_out": assistant_msg.tokens_out,
        "credits_used": assistant_msg.credits_used,
        "latency_ms": assistant_msg.latency_ms,
        "created_at": timestamp(assistant_msg.created_at),
    }
