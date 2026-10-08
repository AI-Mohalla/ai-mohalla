from time import perf_counter

from sqlalchemy.orm import Session

from app.domain.models import Preference, Run, RunStatus, Trace
from app.orchestration.evaluate import evaluate_result
from app.orchestration.select import select_capability
from app.orchestration.understand import understand_task
from app.persistence.models import RunRow
from app.providers.base import CompletionRequest
from app.providers.factory import get_adapter
from app.registry.catalog import capabilities_from_rows


class Orchestrator:
    def __init__(self, session: Session) -> None:
        self.session = session

    async def run(self, goal: str, preference: Preference) -> Run:
        understanding = understand_task(goal)
        capabilities = capabilities_from_rows(self.session)
        capability, reason = select_capability(capabilities, preference, understanding)
        adapter = get_adapter(capability.provider_key)

        started = perf_counter()
        try:
            raw = await adapter.complete(
                CompletionRequest(
                    prompt=goal,
                    model_id=capability.model_id,
                    capability_name=capability.name,
                )
            )
            accepted = evaluate_result(raw)
            latency_ms = int((perf_counter() - started) * 1000)
            run = Run(
                goal=goal,
                preference=preference,
                status=RunStatus.SUCCEEDED,
                output=accepted.text,
                trace=Trace(
                    capability_id=capability.id,
                    capability_name=capability.name,
                    selection_reason=reason,
                    provider_key=adapter.key,
                    latency_ms=latency_ms,
                    cost_tier=capability.cost_tier,
                    fallback_used=False,
                ),
            )
        except Exception as exc:
            latency_ms = int((perf_counter() - started) * 1000)
            run = Run(
                goal=goal,
                preference=preference,
                status=RunStatus.FAILED,
                output="",
                error=str(exc),
                trace=Trace(
                    capability_id=capability.id,
                    capability_name=capability.name,
                    selection_reason=reason,
                    provider_key=capability.provider_key,
                    latency_ms=latency_ms,
                    cost_tier=capability.cost_tier,
                    fallback_used=False,
                ),
            )

        self._persist(run)
        return run

    def _persist(self, run: Run) -> None:
        trace = run.trace
        self.session.add(
            RunRow(
                id=run.id,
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
