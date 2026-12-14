"""Shared single-attempt execution. Admission is committed before remote work."""
import asyncio
from datetime import datetime, timezone, timedelta
from time import perf_counter
from sqlalchemy import update
from sqlalchemy.orm import Session
from app.config import settings
from app.persistence.models import ExecutionRow
from app.providers.base import CompletionRequest, ProviderError, DeliveryState
from app.providers.factory import get_adapter
from app.providers.limits import reserve


def now():
    return datetime.now(timezone.utc)


def snapshot(capability, prompt: str, **extra):
    return {"version": "execution-v1", "capability": capability.model_dump(mode="json"),
            "prompt": prompt, "mode": settings.provider_mode,
            "provider_identity": "anthropic" if capability.provider_key == "anthropic" else "openai-compatible endpoint",
            "adapter_key": capability.provider_key,
            "system_prompt": "You are AI Mohalla. Accomplish the user's goal clearly. Do not mention model names unless asked." if capability.provider_key == "openai_compatible" else None,
            "sampling": {"temperature": 0.3} if capability.provider_key == "openai_compatible" else {}, "max_output_tokens": 2048,
            "timeout_seconds": min(60, settings.provider_timeout_seconds), **extra}


async def execute(db: Session, execution: ExecutionRow, adapter=None, remaining_seconds: float | None = None):
    """Caller owns a session; no DB transaction is held across the network await."""
    config = execution.configuration
    started = perf_counter()
    try:
        with db.begin_nested():
            claimed = db.execute(
                update(ExecutionRow)
                .where(ExecutionRow.id == execution.id, ExecutionRow.status == "pending")
                .values(status="dispatching", started_at=now())
            )
            if claimed.rowcount == 1:
                if config["mode"] != settings.provider_mode:
                    raise ProviderError(
                        "Execution mode changed; create a new request.",
                        delivery_state=DeliveryState.NOT_DISPATCHED,
                    )
                adapter = adapter or get_adapter(config["capability"]["provider_key"])
                reserve(db, config["capability"]["provider_key"])
    except ProviderError as exc:
        db.execute(
            update(ExecutionRow)
            .where(ExecutionRow.id == execution.id, ExecutionRow.status == "pending")
            .values(
                status="failed",
                error=str(exc),
                finished_at=now(),
                metadata_json={
                    "error_category": exc.code.value,
                    "delivery_state": exc.delivery_state.value,
                    "retry_after_seconds": exc.retry_after_seconds,
                },
            )
        )
        db.commit()
        db.refresh(execution)
        return execution
    db.commit()
    if claimed.rowcount != 1:
        db.refresh(execution)
        return execution
    metadata = {"adapter": adapter.key, "is_mock": adapter.key == "mock", "attempt": 1}
    output, error, status = "", None, "failed"
    cancelled = False
    try:
        async with asyncio.timeout(min(config["timeout_seconds"], remaining_seconds) if remaining_seconds is not None else config["timeout_seconds"]):
            result = await adapter.complete(
                CompletionRequest(
                    prompt=config["prompt"],
                    model_id=config["capability"]["model_id"],
                    capability_name=config["capability"]["name"],
                    max_output_tokens=config["max_output_tokens"],
                    json_mode=config.get("routing_options", {}).get("require_json_mode", False),
                    temperature=config.get("sampling", {}).get("temperature"),
                )
            )
        if len(result.text) > 200_000:
            raise ProviderError("Provider output exceeded the storage limit.", delivery_state=DeliveryState.RESPONSE_RECEIVED)
        output, status = result.text, "succeeded"
        metadata.update(result.model_dump(exclude={"text"}, mode="json"))
        metadata["delivery_state"] = "response_received"
    except ProviderError as exc:
        error = str(exc)
        status = "outcome_unknown" if exc.delivery_state == DeliveryState.UNKNOWN else "failed"
        metadata.update(
            error_category=exc.code.value,
            delivery_state=exc.delivery_state.value,
            retry_after_seconds=exc.retry_after_seconds,
        )
    except asyncio.CancelledError:
        cancelled = True
        error, status = "Execution interrupted; remote outcome unknown. Not retried.", "outcome_unknown"
        metadata.update(error_category="cancelled", delivery_state="unknown")
    except TimeoutError:
        error, status = "Execution was interrupted; remote outcome is unknown. It will not be retried.", "outcome_unknown"
        metadata.update(error_category="timeout", delivery_state="unknown")
    except Exception:
        error, status = "The run could not be completed. Please try again.", "outcome_unknown"
        metadata.update(error_category="unknown", delivery_state="unknown")
    metadata["latency_ms"] = int((perf_counter() - started) * 1000)
    # Recovery or lease loss may have fenced this attempt while the provider was running.
    db.execute(update(ExecutionRow).where(ExecutionRow.id == execution.id, ExecutionRow.status == "dispatching")
               .values(status=status, output=output, error=error, metadata_json=metadata, finished_at=now()))
    db.commit()
    db.refresh(execution)
    if cancelled:
        raise asyncio.CancelledError
    return execution


def recover_tasks(db: Session):
    """Only expired task attempts; Labs recovery is fenced by its job lease."""
    from app.persistence.models import RunRow
    from sqlalchemy import select
    threshold = now() - timedelta(seconds=180)
    runs = db.scalars(select(RunRow).where(RunRow.status == "running", RunRow.created_at < threshold)).all()
    for run in runs:
        execution = db.scalar(select(ExecutionRow).where(ExecutionRow.run_id == run.id))
        if execution and execution.status == "succeeded":
            # The provider result may have committed before the task projection failed.
            run.status, run.output, run.error = "succeeded", execution.output, None
            config, meta = execution.configuration, execution.metadata_json
            capability = config["capability"]
            run.capability_id, run.capability_name = capability["id"], capability["name"]
            run.provider_key = meta.get("adapter", capability["provider_key"])
            run.selection_reason = config.get("selection_reason", "Recorded execution")
            run.cost_tier, run.latency_ms = capability["cost_tier"], meta.get("latency_ms", 0)
        else:
            run.status, run.error = "failed", "Execution interrupted; inspect recorded details before trying again."
            if execution and execution.status in {"pending", "dispatching"}:
                db.execute(update(ExecutionRow).where(ExecutionRow.id == execution.id,
                    ExecutionRow.status.in_(["pending", "dispatching"])).values(status="outcome_unknown",
                    error="Execution interrupted; outcome unknown. No automatic retry.", finished_at=now()))
        run.active_owner = None
    db.commit()
