import asyncio
import logging
from time import perf_counter

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.domain.models import Preference, Run, RunStatus, Trace
from app.domain.registry import build_registry_snapshot
from app.orchestration.evaluate import evaluate_result
from app.orchestration.select import NoAvailableCapabilitiesError, select_capability
from app.orchestration.understand import understand_task
from app.persistence.models import RunRow
from app.providers.base import CompletionRequest, ProviderError
from app.providers.factory import get_adapter
from app.registry.catalog import capabilities_from_rows

logger = logging.getLogger(__name__)


class Orchestrator:
    def __init__(self, session: Session, user_id: str | None = None) -> None:
        self.session = session
        self.user_id = user_id

    async def run(self, goal: str, preference: Preference) -> Run:
        started = perf_counter()
        capability = None
        provider_key = None
        reason = ""
        try:
            understanding = understand_task(goal)
            capabilities = await asyncio.to_thread(capabilities_from_rows, self.session)
            snapshot = build_registry_snapshot(capabilities)
            capability, reason = select_capability(
                list(snapshot.capabilities), preference, understanding,
                registry_revision=snapshot.revision,
            )
            provider_key = capability.provider_key
            adapter = get_adapter(provider_key)
            provider_key = adapter.key
            started = perf_counter()
            raw = await adapter.complete(
                CompletionRequest(
                    prompt=goal,
                    model_id=capability.model_id,
                    capability_name=capability.name,
                )
            )
            accepted = evaluate_result(raw)
            run = Run(goal=goal, preference=preference, output=accepted.text)
        except SQLAlchemyError:
            # Database failures are reported by the HTTP boundary, not as model failures.
            raise
        except (ProviderError, NoAvailableCapabilitiesError) as exc:
            run = Run(goal=goal, preference=preference, status=RunStatus.FAILED, error=str(exc))
        except Exception as exc:
            logger.error("Unexpected orchestration failure (%s)", type(exc).__name__)
            run = Run(
                goal=goal,
                preference=preference,
                status=RunStatus.FAILED,
                error="The run could not be completed. Please try again.",
            )

        if capability is not None:
            run.trace = Trace(
                capability_id=capability.id,
                capability_name=capability.name,
                selection_reason=reason,
                provider_key=provider_key or capability.provider_key,
                latency_ms=int((perf_counter() - started) * 1000),
                cost_tier=capability.cost_tier,
                fallback_used=False,
            )
        await asyncio.to_thread(self._persist, run)
        return run

    def _persist(self, run: Run) -> None:
        trace = run.trace
        self.session.add(
            RunRow(
                id=run.id,
                user_id=self.user_id,
                goal=run.goal,
                preference=run.preference.value,
                status=run.status.value,
                output=run.output,
                error=run.error,
                capability_id=trace.capability_id if trace else None,
                capability_name=trace.capability_name if trace else None,
                selection_reason=trace.selection_reason if trace else None,
                provider_key=trace.provider_key if trace else None,
                latency_ms=trace.latency_ms if trace else None,
                cost_tier=trace.cost_tier if trace else None,
                fallback_used=trace.fallback_used if trace else False,
                created_at=run.created_at,
            )
        )
        self.session.commit()
