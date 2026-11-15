"""Run `uv run python -m app.worker` alongside the API. One local worker initially."""
import asyncio
import logging
from datetime import timedelta
from uuid import uuid4
from sqlalchemy import select, update, or_
from app.persistence import database as persistence
from app.persistence.models import ExperimentRow, ExecutionRow
from app.orchestration.execution import now, execute, recover_tasks

logger = logging.getLogger(__name__)


def recover(db):
    recover_tasks(db)
    expired = db.scalars(select(ExperimentRow).where(or_(
        (ExperimentRow.status == "running") & (ExperimentRow.lease_until < now()),
        (ExperimentRow.status == "queued") & (ExperimentRow.deadline < now())))).all()
    for row in expired:
        changed = db.execute(update(ExperimentRow).execution_options(synchronize_session="fetch").where(ExperimentRow.id == row.id,
            ExperimentRow.status == row.status, ExperimentRow.lease_token == row.lease_token,
            or_(ExperimentRow.lease_until < now(), ExperimentRow.status == "queued"))
            .values(status="interrupted", active_owner=None, lease_token=None, lease_until=None))
        if changed.rowcount:
            db.execute(update(ExecutionRow).where(ExecutionRow.experiment_id == row.id, ExecutionRow.status == "dispatching")
                .values(status="outcome_unknown", error="Worker interrupted; remote outcome unknown. Not retried.", finished_at=now()))
            db.execute(update(ExecutionRow).where(ExecutionRow.experiment_id == row.id, ExecutionRow.status == "pending")
                .values(status="cancelled", error="Comparison interrupted before this call.", finished_at=now()))
    db.commit()


def claim():
    with persistence.SessionLocal() as db:
        recover(db)
        identifiers = db.scalars(select(ExperimentRow.id).where(ExperimentRow.status == "queued").order_by(ExperimentRow.created_at).limit(10)).all()
        for identifier in identifiers:
            token = str(uuid4())
            changed = db.execute(update(ExperimentRow).execution_options(synchronize_session="fetch").where(ExperimentRow.id == identifier, ExperimentRow.status == "queued",
                ExperimentRow.cancel_requested == False).values(status="running", lease_token=token, lease_until=now()+timedelta(seconds=30)))
            db.commit()
            if changed.rowcount:
                return identifier, token
    return None


async def heartbeat(identifier, token):
    while True:
        await asyncio.sleep(5)
        with persistence.SessionLocal() as db:
            changed = db.execute(update(ExperimentRow).execution_options(synchronize_session="fetch").where(ExperimentRow.id == identifier,
                ExperimentRow.lease_token == token, ExperimentRow.status == "running",
                ExperimentRow.lease_until > now()).values(lease_until=now()+timedelta(seconds=30)))
            db.commit()
            if not changed.rowcount:
                return


async def process(identifier, token):
    beat = asyncio.create_task(heartbeat(identifier, token))
    try:
        while True:
            with persistence.SessionLocal() as db:
                job = db.scalar(select(ExperimentRow).where(ExperimentRow.id == identifier).with_for_update())
                if job.lease_token != token or job.status != "running" or job.lease_until.replace(tzinfo=now().tzinfo) <= now():
                    return
                remaining = (job.deadline.replace(tzinfo=now().tzinfo)-now()).total_seconds()
                if job.cancel_requested or remaining <= 0:
                    db.execute(update(ExecutionRow).where(ExecutionRow.experiment_id == identifier, ExecutionRow.status == "pending")
                        .values(status="cancelled", error="Cancelled before dispatch." if job.cancel_requested else "Comparison deadline reached.", finished_at=now()))
                execution = db.scalar(select(ExecutionRow).where(ExecutionRow.experiment_id == identifier, ExecutionRow.status == "pending").order_by(ExecutionRow.ordinal).limit(1))
                if execution is None:
                    statuses = list(db.scalars(select(ExecutionRow.status).where(ExecutionRow.experiment_id == identifier)))
                    job.status = ("cancelled" if job.cancel_requested else "succeeded" if all(s == "succeeded" for s in statuses)
                                  else "partial" if "succeeded" in statuses else "failed")
                    job.active_owner, job.lease_token, job.lease_until = None, None, None
                    db.commit()
                    return
                # Freeze the remaining allowed call time; execute commits dispatch intent before await.
                await execute(db, execution, remaining_seconds=remaining)
    finally:
        beat.cancel()
        try:
            await beat
        except asyncio.CancelledError:
            pass


async def main():
    while True:
        try:
            work = claim()
            if work:
                await process(*work)
            else:
                await asyncio.sleep(2)
        except Exception as exc:
            logger.error("Worker iteration failed (%s); lease recovery will preserve uncertain work.", type(exc).__name__)
            await asyncio.sleep(2)


if __name__ == "__main__":
    asyncio.run(main())
