import asyncio

from fastapi import APIRouter, Depends, HTTPException, Header, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth import auth_router, current_user, trusted_write
from app.api.schemas import CapabilityOut, RunCreate, RunOut, RunPage
from app.orchestration.pipeline import Orchestrator, RequestConflict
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


@api_router.post("/v1/runs", response_model=RunOut, responses={409: {"description": "Request already active or conflicting identity"}, 401: {"description": "Sign-in required"}, 403: {"description": "Untrusted write origin"}, 415: {"description": "JSON required"}, 503: {"description": "Run persistence unavailable"}})
async def create_run(
    body: RunCreate,
    session: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
    _: None = Depends(trusted_write),
    idempotency_key: str | None = Header(default=None, max_length=128, min_length=1),
) -> RunOut:
    orchestrator = Orchestrator(session, user_id=user.id)
    try:
        recover_tasks(session)
        run = await orchestrator.run(body.goal, body.preference, idempotency_key)
    except RequestConflict as exc:
        if exc.mismatch:
            raise HTTPException(409, "Another task is active, or this request key was used for a different task.")
        saved = owned(session, RunRow, exc.run_id, user.id)
        if saved.status == "running":
            raise HTTPException(409, {"message": "Task already admitted. Check saved status.", "run_id": saved.id})
        return run_out(session, saved)
    except SQLAlchemyError as exc:
        await asyncio.to_thread(session.rollback)
        raise HTTPException(
            status_code=503,
            detail="The run could not be saved. Please try again later.",
        ) from exc
    return run_out(session, session.get(RunRow, run.id))


from app.api.records import owned, run_out, page, timestamp
from app.persistence.models import RunRow
from app.orchestration.execution import recover_tasks


@api_router.get("/v1/runs", response_model=RunPage)
def list_runs(limit: int = Query(20, ge=1, le=100), cursor: str | None = None,
              session: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    recover_tasks(session)
    rows, next_cursor = page(session, RunRow, user.id, limit, cursor)
    return {"items": [{"run_id": r.id, "goal": r.goal, "status": r.status, "created_at": timestamp(r.created_at),
                        "preview": r.output[:180]} for r in rows], "next_cursor": next_cursor}


@api_router.get("/v1/runs/{run_id}", response_model=RunOut)
def get_run(run_id: str, session: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    recover_tasks(session)
    return run_out(session, owned(session, RunRow, run_id, user.id))

from app.api.labs import labs_router
from app.api.foundation import foundation_router
from app.api.chat import chat_router
from app.api.workflows import workflows_router
from app.api.billing import billing_router
from app.api.history import history_router
from app.api.providers import providers_router

api_router.include_router(labs_router)

from app.api.routing import routing_router
api_router.include_router(routing_router)
api_router.include_router(foundation_router)
api_router.include_router(chat_router)
api_router.include_router(workflows_router)
api_router.include_router(billing_router)
api_router.include_router(history_router)
api_router.include_router(providers_router)
