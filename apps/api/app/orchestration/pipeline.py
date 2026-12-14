import hashlib
import json
from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.billing.service import record_usage
from app.domain.models import Preference, Run, RunStatus, Trace
from app.domain.registry import build_registry_snapshot
from app.orchestration.select import NoAvailableCapabilitiesError, select_capability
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
            configured = [c for c in capabilities if c.available and is_configured(c.provider_key)]
            catalog = build_registry_snapshot(configured or capabilities)
            capability, reason = select_capability(list(catalog.capabilities), preference, understand_task(goal), registry_revision=catalog.revision)
            run.trace = Trace(capability_id=capability.id, capability_name=capability.name,
                selection_reason=reason, provider_key=capability.provider_key, latency_ms=0,
                cost_tier=capability.cost_tier, fallback_used=False)
            record = ExecutionRow(id=str(uuid4()), user_id=self.user_id, run_id=run.id,
                configuration=snapshot(capability, goal, registry_revision=catalog.revision, selection_reason=reason))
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
            usage = executed_record.metadata_json.get("usage") or {}
            record_usage(
                self.session,
                user_id=self.user_id,
                source_type="run",
                source_id=run.id,
                provider_key=executed_record.metadata_json.get("adapter", capability.provider_key),
                model_id=capability.model_id,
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
