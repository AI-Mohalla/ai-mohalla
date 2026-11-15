"""Explicit, bounded comparisons. No provider calls occur in HTTP handlers."""
import json
from datetime import timedelta
from typing import Literal
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.schemas import ComparisonOut, ComparisonPage, CandidatePage, ExecutionOut
from app.api.auth import current_user, trusted_write
from app.api.records import owned, execution_out, page, timestamp
from app.config import settings
from app.persistence.database import get_session
from app.persistence.models import ExperimentRow, ExecutionRow, AssessmentRow, UserRow
from app.providers.base import ProviderError
from app.providers.factory import get_adapter
from app.registry.catalog import capabilities_from_rows
from app.orchestration.execution import now, snapshot

labs_router = APIRouter(prefix="/v1/labs", tags=["Experiment Labs"])


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    capability_id: str = Field(min_length=1, max_length=64)
    instructions: str = Field(default="", max_length=4000)


class ComparisonCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: str = Field(min_length=1, max_length=20000)
    candidates: list[Candidate] = Field(min_length=2, max_length=3)
    repetitions: int = Field(default=1, ge=1, le=3, strict=True)
    max_output_tokens: int = Field(default=2048, ge=1, le=4096, strict=True)


class AssessmentCreate(BaseModel):
    kind: Literal["human", "valid_json", "required_phrases"]
    rating: Literal["acceptable", "needs_changes", "unusable"] | None = None
    notes: str = Field(default="", max_length=4000)
    phrases: list[str] = Field(default_factory=list, max_length=20)


def comparison_out(db, row):
    executions = db.scalars(select(ExecutionRow).where(ExecutionRow.experiment_id == row.id).order_by(ExecutionRow.ordinal)).all()
    return {"id": row.id, "goal": row.goal, "config": row.config, "status": row.status,
        "cancel_requested": row.cancel_requested, "created_at": timestamp(row.created_at), "deadline": timestamp(row.deadline),
        "lease_until": timestamp(row.lease_until),
        "executions": [execution_out(db, item) for item in executions]}


@labs_router.get("/candidates", response_model=CandidatePage)
def candidates(db: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    items = []
    for c in capabilities_from_rows(db):
        if not c.available:
            continue
        try:
            get_adapter(c.provider_key)
        except ProviderError:
            continue
        items.append({"id": c.id, "name": c.name, "model": c.model_id, "provider": c.provider_key,
                      "mode": settings.provider_mode, "supported_settings": ["max_output_tokens"], "max_output_tokens": 4096})
    return {"items": items, "mode": settings.provider_mode}


@labs_router.post("", response_model=ComparisonOut, status_code=202, dependencies=[Depends(trusted_write)])
def create(body: ComparisonCreate, db: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    if not body.goal.strip():
        raise HTTPException(422, "Enter a task.")
    available = {c.id: c for c in capabilities_from_rows(db) if c.available}
    configs = []
    for index, candidate in enumerate(body.candidates):
        capability = available.get(candidate.capability_id)
        if capability is None:
            raise HTTPException(422, "A selected capability is unavailable.")
        try:
            get_adapter(capability.provider_key)
        except ProviderError:
            raise HTTPException(422, "A selected provider is not configured.") from None
        prompt = body.goal.strip() + ("\n\nAdditional instructions:\n" + candidate.instructions if candidate.instructions else "")
        configs.append(snapshot(capability, prompt, max_output_tokens=body.max_output_tokens,
                                candidate_index=index, instructions=candidate.instructions))
    identifier = str(uuid4())
    row = ExperimentRow(id=identifier, user_id=user.id, active_owner=user.id, goal=body.goal.strip(),
        config={**body.model_dump(), "version": "comparison-v1", "mode": settings.provider_mode,
                "timeout_seconds": min(60, settings.provider_timeout_seconds), "deadline_seconds": 600, "automatic_retries": False},
        deadline=now()+timedelta(minutes=10))
    db.add(row)
    try:
        db.flush()
        for index, config in enumerate(configs):
            for repetition in range(body.repetitions):
                db.add(ExecutionRow(id=str(uuid4()), user_id=user.id, experiment_id=identifier,
                    ordinal=index*body.repetitions+repetition,
                    configuration={**config, "repetition": repetition+1}))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "You already have a queued or running comparison.") from None
    return comparison_out(db, row)


@labs_router.get("", response_model=ComparisonPage)
def listing(limit: int = Query(20, ge=1, le=100), cursor: str | None = None,
            db: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    rows, next_cursor = page(db, ExperimentRow, user.id, limit, cursor)
    return {"items": [{"id": r.id, "goal": r.goal, "status": r.status, "created_at": timestamp(r.created_at)} for r in rows], "next_cursor": next_cursor}


@labs_router.get("/{identifier}", response_model=ComparisonOut)
def detail(identifier: str, db: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    return comparison_out(db, owned(db, ExperimentRow, identifier, user.id))


@labs_router.post("/{identifier}/cancel", response_model=ComparisonOut, dependencies=[Depends(trusted_write)])
def cancel(identifier: str, db: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    row = owned(db, ExperimentRow, identifier, user.id)
    row.cancel_requested = True
    # Queued work can be cancelled even while the worker is offline.
    if row.status == "queued":
        from sqlalchemy import update
        changed = db.execute(update(ExperimentRow).where(ExperimentRow.id == identifier, ExperimentRow.status == "queued")
            .values(status="cancelled", active_owner=None, cancel_requested=True))
        if changed.rowcount:
            db.execute(update(ExecutionRow).where(ExecutionRow.experiment_id == identifier, ExecutionRow.status == "pending")
                .values(status="cancelled", finished_at=now()))
    db.commit()
    db.refresh(row)
    return comparison_out(db, row)


@labs_router.get("/{identifier}/export")
def export(identifier: str, db: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    data = comparison_out(db, owned(db, ExperimentRow, identifier, user.id))
    return JSONResponse(jsonable_encoder({"schema_version": "mohalla-comparison-v1", "comparison": data,
        "limitations": ["Hosted models can change; repeated output is not guaranteed.",
            "Usage is provider-reported; unknown usage is not zero. No monetary costs are measured.",
            "Human opinions and deterministic checks are not correctness certification.",
            "OpenAI-compatible requests use adapter system instructions and fixed temperature 0.3; Anthropic uses its default sampling."]}),
        headers={"Content-Disposition": f'attachment; filename="comparison-{identifier}.json"'})


@labs_router.post("/{identifier}/executions/{execution_id}/assessments", response_model=ExecutionOut, dependencies=[Depends(trusted_write)])
def assess(identifier: str, execution_id: str, body: AssessmentCreate,
           db: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    owned(db, ExperimentRow, identifier, user.id)
    execution = owned(db, ExecutionRow, execution_id, user.id)
    if execution.experiment_id != identifier:
        raise HTTPException(404, "Record not found.")
    if execution.status != "succeeded":
        raise HTTPException(409, "Only completed outputs can be assessed.")
    value = body.model_dump()
    if body.kind == "human":
        if body.rating is None:
            raise HTTPException(422, "Choose an assessment.")
    elif body.kind == "valid_json":
        try:
            json.loads(execution.output, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
            value["passed"] = True
        except (ValueError, TypeError):
            value["passed"] = False
    else:
        if not body.phrases or any(not x.strip() or len(x)>500 for x in body.phrases):
            raise HTTPException(422, "Supply 1–20 nonempty phrases, up to 500 characters each.")
        value["missing"] = [x for x in body.phrases if x not in execution.output]
        value["passed"] = not value["missing"]
    db.add(AssessmentRow(id=str(uuid4()), execution_id=execution.id, user_id=user.id,
        kind=body.kind, value=value, version="assessment-v1"))
    db.commit()
    return execution_out(db, execution)
