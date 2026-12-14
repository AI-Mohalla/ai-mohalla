"""Owner-scoped record serialization; explicit fields keep credentials out."""
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import select, or_, and_
from app.persistence.models import RunRow, ExecutionRow, AssessmentRow, AttemptRow
from app.orchestration.execution import recover_tasks


def timestamp(value):
    return value.replace(tzinfo=timezone.utc) if value is not None and value.tzinfo is None else value


def execution_out(db, row):
    assessments = db.scalars(select(AssessmentRow).where(AssessmentRow.execution_id == row.id).order_by(AssessmentRow.created_at, AssessmentRow.id)).all()
    return {"id": row.id, "ordinal": row.ordinal, "configuration": row.configuration,
            "status": row.status, "output": row.output, "error": row.error, "metadata": row.metadata_json,
            "started_at": timestamp(row.started_at), "finished_at": timestamp(row.finished_at),
            "attempts": [{"ordinal": a.ordinal, "configuration": a.configuration, "status": a.status,
                "error": a.error, "metadata": a.metadata_json, "started_at": timestamp(a.started_at),
                "finished_at": timestamp(a.finished_at)} for a in db.scalars(select(AttemptRow).where(AttemptRow.execution_id == row.id).order_by(AttemptRow.ordinal))],
            "assessments": [{"id": a.id, "kind": a.kind, "value": a.value, "version": a.version,
                             "author_id": a.user_id, "created_at": timestamp(a.created_at)} for a in assessments]}


def run_out(db, row):
    execution = db.scalar(select(ExecutionRow).where(ExecutionRow.run_id == row.id))
    trace = None if not row.capability_id else {name: getattr(row, name) for name in (
        "capability_id", "capability_name", "selection_reason", "provider_key", "latency_ms", "cost_tier", "fallback_used")}
    return {"run_id": row.id, "goal": row.goal, "preference": row.preference, "status": row.status,
            "output": row.output, "error": row.error, "created_at": timestamp(row.created_at), "trace": trace,
            "execution": execution_out(db, execution) if execution else None}


def owned(db, model, identifier, user_id):
    row = db.scalar(select(model).where(model.id == identifier, model.user_id == user_id))
    if row is None:
        raise HTTPException(404, "Record not found.")
    return row


def page(db, model, user_id, limit, cursor):
    query = select(model).where(model.user_id == user_id)
    if cursor:
        anchor = owned(db, model, cursor, user_id)
        query = query.where(or_(model.created_at < anchor.created_at,
            and_(model.created_at == anchor.created_at, model.id < anchor.id)))
    rows = db.scalars(query.order_by(model.created_at.desc(), model.id.desc()).limit(limit + 1)).all()
    return rows[:limit], rows[limit-1].id if len(rows) > limit else None
