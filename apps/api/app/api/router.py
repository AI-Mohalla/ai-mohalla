import asyncio

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth import auth_router, current_user, trusted_write
from app.api.schemas import CapabilityOut, RunCreate, RunOut, TraceOut
from app.orchestration.pipeline import Orchestrator
from app.persistence.database import get_session
from app.persistence.models import UserRow
from app.registry.catalog import capabilities_from_rows

api_router = APIRouter()
api_router.include_router(auth_router)


@api_router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@api_router.get("/v1/capabilities", response_model=list[CapabilityOut])
def list_capabilities(session: Session = Depends(get_session)) -> list[CapabilityOut]:
    return [
        CapabilityOut(
            id=item.id,
            name=item.name,
            purpose=item.purpose,
            supported_tasks=item.supported_tasks,
            cost_tier=item.cost_tier,
            latency_tier=item.latency_tier,
            quality_tier=item.quality_tier,
            available=item.available,
        )
        for item in capabilities_from_rows(session)
    ]


@api_router.post("/v1/runs", response_model=RunOut, responses={401: {"description": "Sign-in required"}, 403: {"description": "Untrusted write origin"}, 415: {"description": "JSON required"}, 503: {"description": "Run persistence unavailable"}})
async def create_run(
    body: RunCreate,
    session: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
    _: None = Depends(trusted_write),
) -> RunOut:
    orchestrator = Orchestrator(session, user_id=user.id)
    try:
        run = await orchestrator.run(body.goal, body.preference)
    except SQLAlchemyError as exc:
        await asyncio.to_thread(session.rollback)
        raise HTTPException(
            status_code=503,
            detail="The run could not be saved. Please try again later.",
        ) from exc
    trace = None
    if run.trace:
        trace = TraceOut(
            capability_id=run.trace.capability_id,
            capability_name=run.trace.capability_name,
            selection_reason=run.trace.selection_reason,
            provider_key=run.trace.provider_key,
            latency_ms=run.trace.latency_ms,
            cost_tier=run.trace.cost_tier,
            fallback_used=run.trace.fallback_used,
        )
    return RunOut(run_id=run.id, status=run.status.value, output=run.output, error=run.error, trace=trace)
