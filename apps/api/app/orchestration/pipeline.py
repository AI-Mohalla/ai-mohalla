import hashlib
import json
from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.billing.service import record_usage
from app.config import settings
from app.domain.catalog import load_facts, facts_for
from app.orchestration.policies import RoutingOptions, make_context, route_policy
from app.persistence.models import RoutingSettingsRow
from app.domain.models import Preference, Run, RunStatus, Trace
from app.domain.registry import build_registry_snapshot
from app.orchestration.select import NoAvailableCapabilitiesError, route_capabilities
from app.orchestration.understand import understand_task
from app.orchestration.execution import execute, snapshot
from app.persistence.models import RunRow, ExecutionRow, RequestKeyRow
from app.providers.base import ProviderError
from app.providers.factory import get_adapter, is_configured
from app.registry.catalog import capabilities_from_rows


class RequestConflict(Exception):
    def __init__(self, run_id, mismatch=False):
        self.run_id, self.mismatch = run_id, mismatch


class Orchestrator:
    def __init__(self, session: Session, user_id: str | None = None):
        self.session, self.user_id = session, user_id

    async def run(self, goal: str, preference: Preference, idempotency_key: str | None = None) -> Run:
        fingerprint = hashlib.sha256(json.dumps([goal, preference.value]).encode()).hexdigest()
        if idempotency_key:
            existing = self.session.scalar(select(RequestKeyRow).where(RequestKeyRow.user_id == self.user_id, RequestKeyRow.key == idempotency_key))
            if existing:
                raise RequestConflict(existing.run_id, existing.fingerprint != fingerprint)
        run = Run(goal=goal, preference=preference)
        row = RunRow(id=run.id, user_id=self.user_id, goal=goal, preference=preference.value,
                     status="running", output="", created_at=run.created_at, active_owner=self.user_id)
        self.session.add(row)
        try:
            self.session.flush()
        except IntegrityError:
            self.session.rollback()
            active = self.session.scalar(select(RunRow).where(RunRow.active_owner == self.user_id))
            if active:
                raise RequestConflict(active.id, True)
            raise
        if idempotency_key:
            self.session.add(RequestKeyRow(id=str(uuid4()), user_id=self.user_id, key=idempotency_key,
                                          fingerprint=fingerprint, run_id=run.id))
        try:
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            existing = self.session.scalar(select(RequestKeyRow).where(RequestKeyRow.user_id == self.user_id, RequestKeyRow.key == idempotency_key))
            if existing:
                raise RequestConflict(existing.run_id, existing.fingerprint != fingerprint)
            raise
        capability, adapter = None, None
        executed_record: ExecutionRow | None = None
        try:
            capabilities = capabilities_from_rows(self.session)
            saved_options = self.session.get(RoutingSettingsRow, self.user_id) if self.user_id else None
            options = RoutingOptions.model_validate(saved_options.options) if saved_options else RoutingOptions(policy=settings.routing_policy)
            configured = [c for c in capabilities if c.available and is_configured(c.provider_key)]
            understanding = understand_task(goal)
            # Untouched legacy path remains available for characterization and existing deployments.
            if options.policy == "legacy_rules" and saved_options is None:
                catalog = build_registry_snapshot(configured or capabilities)
                decision = route_capabilities(list(catalog.capabilities), preference, understanding, registry_revision=catalog.revision)
                if decision.selected_capability_id is None:
                    raise NoAvailableCapabilitiesError(decision.explanation)
                capability = next(c for c in catalog.capabilities if c.id == decision.selected_capability_id)
                reason = decision.explanation
                config = snapshot(capability, goal, registry_revision=catalog.revision, selection_reason=reason,
                    routing_record_version="routing-record-v1", routing_decision=decision.model_dump(mode="json"),
                    catalog_snapshot=catalog.model_dump(mode="json"), task_understanding=understanding.model_dump(mode="json"))
            else:
                catalog = build_registry_snapshot(capabilities)
                facts = load_facts(settings.catalog_facts_path)
                context = make_context(goal, preference, {c.provider_key for c in configured}, options, settings.provider_mode)
                decision = route_policy(context, catalog, facts)
                evidence = dict(routing_record_version="routing-record-v2", routing_decision=decision,
                    catalog_snapshot=catalog.model_dump(mode="json"), facts_snapshot=facts.model_dump(mode="json"),
                    registry_revision=catalog.revision, selection_reason=decision['explanation'],
                    task_understanding=understanding.model_dump(mode="json"), routing_options=options.model_dump(mode="json"))
                if decision['selected_capability_id'] is None:
                    self.session.add(ExecutionRow(id=str(uuid4()), user_id=self.user_id, run_id=run.id,
                        configuration=evidence, status="failed", error=decision['explanation']))
                    self.session.commit()
                    raise NoAvailableCapabilitiesError(decision['explanation'])
                by_id = {c.id:c for c in catalog.capabilities}
                capability = by_id[decision['selected_capability_id']]
                reason = decision['explanation']
                def configuration(c):
                    f = facts_for(c, facts)
                    return snapshot(c, goal, **evidence, max_output_tokens=options.max_output_tokens,
                        model_facts=f.model_dump(mode="json"), reserved_estimated_cost_usd=f.estimate(context.input_tokens, options.max_output_tokens))
                config = configuration(capability)
                config['fallback_configurations'] = [configuration(by_id[i]) for i in decision['fallbacks']]
            run.trace = Trace(capability_id=capability.id, capability_name=capability.name,
                selection_reason=reason, provider_key=capability.provider_key, latency_ms=0,
                cost_tier=capability.cost_tier, fallback_used=False)
            record = ExecutionRow(id=str(uuid4()), user_id=self.user_id, run_id=run.id, configuration=config)
            self.session.add(record)
            self.session.commit()
            # Resolve before dispatch; the shared executor also handles resolution for Labs.
            try:
                adapter = get_adapter(capability.provider_key)
            except ProviderError:
                pass
            executed_record = await execute(self.session, record, adapter)
            run.output, run.error = executed_record.output, executed_record.error
            run.status = RunStatus.SUCCEEDED if executed_record.status == "succeeded" else RunStatus.FAILED
            actual = executed_record.metadata_json.get("executed_capability")
            if actual:
                run.trace.capability_id, run.trace.capability_name = actual["id"], actual["name"]
                run.trace.cost_tier = actual["cost_tier"]
                run.trace.fallback_used = executed_record.metadata_json.get("fallback_used", False)
            run.trace.provider_key = executed_record.metadata_json.get("adapter", capability.provider_key)
            run.trace.latency_ms = executed_record.metadata_json.get("latency_ms", 0)
        except (ProviderError, NoAvailableCapabilitiesError) as exc:
            run.status, run.error = RunStatus.FAILED, str(exc)
        self._persist(run)
        if (
            self.user_id
            and executed_record is not None
            and executed_record.status == "succeeded"
            and capability is not None
        ):
            actual = executed_record.metadata_json.get("executed_capability")
            usage = executed_record.metadata_json.get("usage") or {}
            record_usage(
                self.session,
                user_id=self.user_id,
                source_type="run",
                source_id=run.id,
                provider_key=executed_record.metadata_json.get("adapter", capability.provider_key),
                model_id=actual["model_id"] if actual else capability.model_id,
                input_tokens=usage.get("input_tokens"),
                output_tokens=usage.get("output_tokens"),
                credits_charged=0,
                is_finalized=True,
            )
        return run

    def _persist(self, run):
        row = self.session.get(RunRow, run.id)
        row.status, row.output, row.error = run.status.value, run.output, run.error
        row.active_owner = None
        if run.trace:
            for key, value in run.trace.model_dump().items():
                setattr(row, key, value)
        self.session.commit()
