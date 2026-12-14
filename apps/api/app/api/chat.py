"""Chat Mode sessions, multi-turn orchestration, streaming, and centralized model registry endpoints."""
import json
from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.auth import current_user, trusted_write
from app.api.records import owned, timestamp
from app.api.schemas import (
    ChatMessageOut,
    ChatSessionCreate,
    ChatSessionDetailOut,
    ChatSessionSummaryOut,
    ChatTurnOut,
    ModelRegistryOut,
)
from app.billing.credits import InsufficientCreditsError
from app.domain.models import Preference
from app.orchestration.chat_pipeline import ChatOrchestrator
from app.persistence.database import get_session
from app.persistence.models import ChatMessageRow, ChatSessionRow, UserRow
from app.providers.factory import is_configured, user_provider_sources
from app.registry.models_catalog import models_for_user

chat_router = APIRouter(tags=["Chat & Model Registry"])


class ChatSessionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)] | None = None
    default_preference: Preference | None = None


class ChatMessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]
    preference: Preference | None = None


def _message_out(row: ChatMessageRow) -> ChatMessageOut:
    return ChatMessageOut(
        id=row.id,
        session_id=row.session_id,
        role=row.role,
        content=row.content,
        preference=row.preference,
        status=row.status,
        error=row.error,
        routing_decision=row.routing_decision,
        execution_trace=row.execution_trace,
        tokens_in=row.tokens_in,
        tokens_out=row.tokens_out,
        credits_used=row.credits_used,
        latency_ms=row.latency_ms,
        created_at=timestamp(row.created_at),
    )


def _session_summary(row: ChatSessionRow) -> ChatSessionSummaryOut:
    return ChatSessionSummaryOut(
        id=row.id,
        title=row.title,
        default_preference=row.default_preference,
        created_at=timestamp(row.created_at),
        updated_at=timestamp(row.updated_at),
    )


@chat_router.get("/v1/models", response_model=list[ModelRegistryOut])
def list_models(
    session: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> list[ModelRegistryOut]:
    specs = models_for_user(session, user.id)
    sources = user_provider_sources(session, user.id)
    return [
        ModelRegistryOut(
            id=item.id,
            name=item.name,
            provider_key=item.provider_key,
            model_id=item.model_id,
            description=item.description,
            supported_tasks=item.supported_tasks,
            strengths=item.strengths,
            modalities=item.modalities,
            context_window=item.context_window,
            supports_tools=item.supports_tools,
            input_cost_per_1m_usd=item.input_cost_per_1m_usd,
            output_cost_per_1m_usd=item.output_cost_per_1m_usd,
            avg_latency_ms=item.avg_latency_ms,
            quality_tier=item.quality_tier,
            cost_tier=item.cost_tier,
            latency_tier=item.latency_tier,
            min_plan_tier=item.min_plan_tier,
            available=item.available,
            provider_configured=(item.provider_key in sources) or is_configured(item.provider_key),
            credential_source=sources.get(item.provider_key, "mock"),
        )
        for item in specs
    ]


@chat_router.get("/v1/chat/sessions", response_model=list[ChatSessionSummaryOut])
def list_chat_sessions(
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> list[ChatSessionSummaryOut]:
    rows = db.scalars(
        select(ChatSessionRow)
        .where(ChatSessionRow.user_id == user.id)
        .order_by(ChatSessionRow.updated_at.desc(), ChatSessionRow.created_at.desc())
        .limit(limit)
    ).all()
    return [_session_summary(r) for r in rows]


@chat_router.post(
    "/v1/chat/sessions",
    response_model=ChatSessionDetailOut,
    status_code=201,
    dependencies=[Depends(trusted_write)],
)
def create_chat_session(
    body: ChatSessionCreate,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> ChatSessionDetailOut:
    now = datetime.now(timezone.utc)
    row = ChatSessionRow(
        id=str(uuid4()),
        user_id=user.id,
        title=body.title or "New conversation",
        default_preference=body.default_preference.value,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ChatSessionDetailOut(
        **_session_summary(row).model_dump(),
        messages=[],
    )


@chat_router.get("/v1/chat/sessions/{session_id}", response_model=ChatSessionDetailOut)
def get_chat_session(
    session_id: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> ChatSessionDetailOut:
    row = owned(db, ChatSessionRow, session_id, user.id)
    messages = db.scalars(
        select(ChatMessageRow)
        .where(ChatMessageRow.session_id == row.id)
        .order_by(ChatMessageRow.created_at.asc(), ChatMessageRow.id.asc())
    ).all()
    return ChatSessionDetailOut(
        **_session_summary(row).model_dump(),
        messages=[_message_out(m) for m in messages],
    )


@chat_router.patch(
    "/v1/chat/sessions/{session_id}",
    response_model=ChatSessionSummaryOut,
    dependencies=[Depends(trusted_write)],
)
def update_chat_session(
    session_id: str,
    body: ChatSessionUpdate,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> ChatSessionSummaryOut:
    row = owned(db, ChatSessionRow, session_id, user.id)
    if body.title is not None:
        row.title = body.title
    if body.default_preference is not None:
        row.default_preference = body.default_preference.value
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return _session_summary(row)


@chat_router.delete(
    "/v1/chat/sessions/{session_id}",
    status_code=204,
    dependencies=[Depends(trusted_write)],
)
def delete_chat_session(
    session_id: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> None:
    row = owned(db, ChatSessionRow, session_id, user.id)
    db.execute(delete(ChatMessageRow).where(ChatMessageRow.session_id == row.id))
    db.delete(row)
    db.commit()


@chat_router.post(
    "/v1/chat/sessions/{session_id}/messages",
    response_model=ChatTurnOut,
    dependencies=[Depends(trusted_write)],
)
async def send_chat_message(
    session_id: str,
    body: ChatMessageCreate,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> ChatTurnOut:
    row = owned(db, ChatSessionRow, session_id, user.id)
    pref = body.preference or Preference(row.default_preference)
    orchestrator = ChatOrchestrator(db, user.id)
    try:
        user_msg, assistant_msg = await orchestrator.send_message(row, body.content, pref)
    except InsufficientCreditsError as exc:
        raise HTTPException(402, str(exc)) from exc
    db.refresh(row)
    return ChatTurnOut(
        session=_session_summary(row),
        user_message=_message_out(user_msg),
        assistant_message=_message_out(assistant_msg),
    )


@chat_router.post(
    "/v1/chat/sessions/{session_id}/messages/stream",
    dependencies=[Depends(trusted_write)],
)
async def stream_chat_message(
    session_id: str,
    body: ChatMessageCreate,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> StreamingResponse:
    row = owned(db, ChatSessionRow, session_id, user.id)
    pref = body.preference or Preference(row.default_preference)
    orchestrator = ChatOrchestrator(db, user.id)

    async def event_stream():
        try:
            async for event_name, payload in orchestrator.stream_message(row, body.content, pref):
                if event_name == "done":
                    turn = ChatTurnOut(
                        session=_session_summary(payload["session"]),
                        user_message=_message_out(payload["user_message"]),
                        assistant_message=_message_out(payload["assistant_message"]),
                    )
                    yield f"event: done\ndata: {turn.model_dump_json()}\n\n"
                else:
                    yield f"event: {event_name}\ndata: {json.dumps(payload)}\n\n"
        except InsufficientCreditsError as exc:
            yield f"event: error\ndata: {json.dumps({'detail': str(exc), 'status': 402})}\n\n"
        except Exception as exc:
            yield f"event: error\ndata: {json.dumps({'detail': str(exc) or 'Streaming failed.'})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
