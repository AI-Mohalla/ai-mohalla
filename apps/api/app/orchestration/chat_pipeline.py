"""Multi-step intelligent Chat Mode orchestration, routing, fallback, and trace assembly."""
import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.billing.credits import (
    InsufficientCreditsError,
    calculate_model_cost,
    release_reservation,
    reserve_credits,
    settle_reservation,
)
from app.billing.service import ensure_user_billing, is_model_allowed_for_plan, record_usage
from app.config import settings
from app.domain.models import ComplexityLevel, ModelSpec, Preference, TaskType, TaskUnderstanding
from app.orchestration.select import ModelRoutingDecision, route_models
from app.orchestration.understand import understand_task
from app.persistence.models import ChatMessageRow, ChatSessionRow
from app.providers.base import CompletionRequest, CompletionResult, ProviderError
from app.providers.factory import (
    configured_providers_for_user,
    get_adapter,
    get_adapter_for_user,
    has_active_user_provider,
    is_configured,
)
from app.registry.models_catalog import models_for_user, models_from_rows


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class PlannedStep:
    step_id: str
    title: str
    task_type: TaskType
    system_tag: str
    instructions: str


def build_execution_plan(understanding: TaskUnderstanding, goal: str) -> list[PlannedStep]:
    """Decompose complex multi-domain requests into sequential specialized steps."""
    if not understanding.requires_multi_step:
        return [
            PlannedStep(
                step_id="step-1",
                title=f"Execute {understanding.task_type.value.title()} Task",
                task_type=understanding.task_type,
                system_tag=f"step:{understanding.task_type.value}",
                instructions=(
                    "You are AI Mohalla. Accomplish the user's goal accurately, clearly, and thoroughly. "
                    "Do not mention internal model names unless asked."
                ),
            )
        ]

    lower = goal.lower()
    if understanding.task_type == TaskType.CODE and TaskType.RESEARCH not in understanding.secondary_tasks:
        return [
            PlannedStep(
                step_id="step-1",
                title="Architecture & Edge-Case Analysis",
                task_type=TaskType.ARCHITECTURE,
                system_tag="step:architecture",
                instructions=(
                    "step:architecture — Analyze the coding objective, identify constraints, data structures, "
                    "interfaces, and edge cases before implementation."
                ),
            ),
            PlannedStep(
                step_id="step-2",
                title="Implementation",
                task_type=TaskType.CODE,
                system_tag="step:code",
                instructions=(
                    "step:code — Using the architectural analysis provided, write clean, modular, "
                    "production-grade implementation code and explain key components."
                ),
            ),
            PlannedStep(
                step_id="step-3",
                title="Verification & Review",
                task_type=TaskType.ANALYSIS,
                system_tag="step:review",
                instructions=(
                    "step:review — Review the proposed implementation for bugs, security risks, missing "
                    "edge cases, and deliver the final polished technical answer."
                ),
            ),
        ]

    if (
        understanding.task_type in {TaskType.RESEARCH, TaskType.ARCHITECTURE}
        or "implementation plan" in lower
        or "architecture" in lower
    ):
        return [
            PlannedStep(
                step_id="step-1",
                title="Research & Requirements Discovery",
                task_type=TaskType.RESEARCH,
                system_tag="step:research",
                instructions=(
                    "step:research — Research the problem space, user expectations, core requirements, "
                    "competitive landscape, and non-functional constraints."
                ),
            ),
            PlannedStep(
                step_id="step-2",
                title="Architecture & System Planning",
                task_type=TaskType.ARCHITECTURE,
                system_tag="step:architecture",
                instructions=(
                    "step:architecture — Convert the research findings into a coherent technical specification: "
                    "system boundaries, database entities, API contracts, security, and scalability."
                ),
            ),
            PlannedStep(
                step_id="step-3",
                title="Technical Synthesis & Implementation Plan",
                task_type=TaskType.WRITING
                if TaskType.CODE not in understanding.secondary_tasks
                else TaskType.CODE,
                system_tag="step:synthesis",
                instructions=(
                    "step:synthesis — Synthesize the upstream research and architecture into a clear, "
                    "actionable, end-to-end technical implementation plan for the user."
                ),
            ),
        ]

    return [
        PlannedStep(
            step_id="step-1",
            title="Context & Evidence Gathering",
            task_type=TaskType.RESEARCH,
            system_tag="step:research",
            instructions="step:research — Gather key facts, dimensions, and considerations relevant to the goal.",
        ),
        PlannedStep(
            step_id="step-2",
            title="Structured Analysis",
            task_type=TaskType.ANALYSIS,
            system_tag="step:analysis",
            instructions="step:analysis — Evaluate trade-offs, structure insights, and resolve ambiguities from step 1.",
        ),
        PlannedStep(
            step_id="step-3",
            title="Final Synthesis",
            task_type=TaskType.WRITING,
            system_tag="step:synthesis",
            instructions="step:synthesis — Produce the final, cohesive, user-ready response.",
        ),
    ]


def estimate_step_credits(
    model: ModelSpec, input_tokens: int | None, output_tokens: int | None, is_mock: bool
) -> int:
    """Estimate credit consumption from token counts and model pricing (non-negative integer)."""
    _, credits = calculate_model_cost(model, input_tokens, output_tokens, is_mock=is_mock)
    return credits


def estimate_chat_plan(
    db: Session,
    user_id: str,
    content: str,
    preference: Preference,
) -> dict:
    """Compute pre-execution structured plan and credit range estimate for Chat Mode."""
    _, balance, plan_row = ensure_user_billing(db, user_id)
    understanding = understand_task(content.strip())
    steps = build_execution_plan(understanding, content.strip())
    all_models = models_for_user(db, user_id)
    allowed_models = [m for m in all_models if is_model_allowed_for_plan(plan_row, m)]
    models_by_id = {m.id: m for m in allowed_models}
    configured = configured_providers_for_user(db, user_id)

    step_estimates = []
    min_total = 0
    max_total = 0
    for step in steps:
        step_u = TaskUnderstanding(
            task_type=step.task_type,
            complexity=understanding.complexity,
            requires_multi_step=understanding.requires_multi_step,
            secondary_tasks=understanding.secondary_tasks,
            confidence=understanding.confidence,
        )
        decision = route_models(allowed_models, preference, step_u, configured_providers=configured)
        chosen = models_by_id.get(decision.selected_model_registry_id or "")
        step_min = max(1, chosen.cost_tier) if chosen else 1
        step_max = max(step_min, (chosen.cost_tier * 2) if chosen else 3)
        min_total += step_min
        max_total += step_max
        step_estimates.append(
            {
                "step_id": step.step_id,
                "title": step.title,
                "task_type": step.task_type.value,
                "model_name": chosen.name if chosen else "Unavailable",
                "provider_key": chosen.provider_key if chosen else "",
                "estimated_credits": step_min,
            }
        )

    available = balance.monthly_remaining + balance.purchased_remaining
    return {
        "task_type": understanding.task_type.value,
        "complexity": understanding.complexity.value,
        "strategy": "multi_step" if len(steps) > 1 else "single_step",
        "steps": step_estimates,
        "estimated_credits": min_total,
        "estimated_min_credits": min_total,
        "estimated_max_credits": max_total,
        "available_credits": available,
        "sufficient_balance": available >= min_total,
        "is_estimate": True,
    }


def validate_response(text: str, *, expected_steps: int) -> dict:
    checks = [
        {"name": "non_empty", "passed": bool(text and text.strip())},
        {"name": "minimum_length", "passed": len(text.strip()) >= 12},
        {"name": "steps_completed", "passed": expected_steps >= 1},
    ]
    return {"passed": all(c["passed"] for c in checks), "checks": checks}


def _auto_title(content: str) -> str:
    collapsed = " ".join(content.strip().split())
    if len(collapsed) <= 64:
        return collapsed or "New conversation"
    return collapsed[:61].rstrip() + "..."


class ChatOrchestrator:
    def __init__(self, db: Session, user_id: str) -> None:
        self.db = db
        self.user_id = user_id

    def _configured_providers(self) -> set[str] | None:
        return configured_providers_for_user(self.db, self.user_id)

    def _resolve_adapter(self, provider_key: str):
        if has_active_user_provider(self.db, self.user_id, provider_key):
            return get_adapter_for_user(self.db, self.user_id, provider_key)
        adapter = get_adapter(provider_key)
        source = "mock" if getattr(adapter, "key", "") == "mock" else "server"
        return adapter, source

    async def _dispatch_with_fallback(
        self,
        *,
        decision: ModelRoutingDecision,
        models_by_id: dict[str, ModelSpec],
        prompt: str,
        system_prompt: str,
        history_messages: list[dict[str, str]] | None = None,
    ) -> tuple[CompletionResult, ModelSpec, bool, str | None, str | None, int, str]:
        ranked = list(decision.ranked_model_ids[:3])
        if not ranked:
            raise ProviderError("No eligible models are available for this step.")

        primary_model = models_by_id[ranked[0]]
        primary_error: str | None = None
        fallback_used = False
        fallback_from: str | None = None

        for index, model_registry_id in enumerate(ranked):
            candidate = models_by_id[model_registry_id]
            started = perf_counter()
            try:
                adapter, credential_source = self._resolve_adapter(candidate.provider_key)
                req = CompletionRequest(
                    prompt=prompt,
                    model_id=candidate.model_id,
                    capability_name=candidate.name,
                    system_prompt=system_prompt,
                    temperature=0.3,
                    max_output_tokens=2048,
                    messages=history_messages,
                )
                async with asyncio.timeout(settings.provider_timeout_seconds):
                    result = await adapter.complete(req)
                latency_ms = int((perf_counter() - started) * 1000)
                if index > 0:
                    fallback_used = True
                    fallback_from = primary_model.name
                return result, candidate, fallback_used, fallback_from, primary_error, latency_ms, credential_source
            except TimeoutError:
                err_msg = "Provider call timed out."
                if index == 0:
                    primary_error = err_msg
                if index == len(ranked) - 1:
                    raise ProviderError(err_msg) from None
            except ProviderError as exc:
                if index == 0:
                    primary_error = str(exc)
                if index == len(ranked) - 1:
                    raise

        raise ProviderError("All candidate models failed.")

    async def send_message(
        self,
        session_row: ChatSessionRow,
        content: str,
        preference: Preference,
    ) -> tuple[ChatMessageRow, ChatMessageRow]:
        cleaned = content.strip()
        prior_rows = self.db.scalars(
            select(ChatMessageRow)
            .where(
                ChatMessageRow.session_id == session_row.id,
                ChatMessageRow.status == "succeeded",
            )
            .order_by(ChatMessageRow.created_at.asc())
        ).all()

        recent_context = [
            f"{m.role}: {m.content[:400]}" for m in prior_rows[-6:]
        ]
        understanding = understand_task(cleaned, context_messages=recent_context)
        plan = build_execution_plan(understanding, cleaned)

        _, _, user_plan = ensure_user_billing(self.db, self.user_id)
        all_models = models_for_user(self.db, self.user_id)
        models = [m for m in all_models if is_model_allowed_for_plan(user_plan, m)]
        models_by_id = {m.id: m for m in models}
        configured_providers = self._configured_providers()

        # Pre-calculate reservation from planned steps before persisting turn.
        reserved_estimate = 0
        for step in plan:
            step_u = TaskUnderstanding(
                task_type=step.task_type,
                complexity=understanding.complexity,
                requires_multi_step=understanding.requires_multi_step,
                secondary_tasks=understanding.secondary_tasks,
                confidence=understanding.confidence,
            )
            preview = route_models(models, preference, step_u, configured_providers=configured_providers)
            chosen = models_by_id.get(preview.selected_model_registry_id or "")
            reserved_estimate += max(1, chosen.cost_tier) if chosen else 1

        assistant_id = str(uuid4())
        reservation = reserve_credits(
            self.db,
            self.user_id,
            amount=reserved_estimate,
            reference_type="chat_message",
            reference_id=assistant_id,
            idempotency_key=f"reserve:chat:{assistant_id}",
            description=f"Reserve credits for Chat Mode ({len(plan)} step(s))",
        )

        user_msg = ChatMessageRow(
            id=str(uuid4()),
            session_id=session_row.id,
            user_id=self.user_id,
            role="user",
            content=cleaned,
            preference=preference.value,
            status="succeeded",
        )
        self.db.add(user_msg)
        if not prior_rows and session_row.title in {"New conversation", "Untitled chat", ""}:
            session_row.title = _auto_title(cleaned)
        session_row.updated_at = _utcnow()
        self.db.commit()

        total_started = perf_counter()
        step_traces: list[dict] = []
        prior_outputs: list[tuple[str, str]] = []
        total_in = 0
        total_out = 0
        total_credits = 0
        any_mock = False
        any_fallback = False
        final_output = ""
        error_message: str | None = None
        selected_summary_models: list[str] = []
        primary_decision: ModelRoutingDecision | None = None

        try:
            for step_index, step in enumerate(plan):
                step_understanding = TaskUnderstanding(
                    task_type=step.task_type,
                    complexity=understanding.complexity,
                    requires_multi_step=understanding.requires_multi_step,
                    secondary_tasks=understanding.secondary_tasks,
                    confidence=understanding.confidence,
                    notes=understanding.notes,
                )
                decision = route_models(
                    models,
                    preference,
                    step_understanding,
                    configured_providers=configured_providers,
                )
                if primary_decision is None:
                    primary_decision = decision

                if prior_outputs:
                    upstream_block = "\n\n".join(
                        f"## Upstream Output — {title}\n{text}" for title, text in prior_outputs
                    )
                    step_prompt = (
                        f"User goal:\n{cleaned}\n\n"
                        f"Prior step outputs to build upon:\n{upstream_block}\n\n"
                        f"Your current step ({step.title}): produce the next output using the context above."
                    )
                    history_msgs = None
                else:
                    step_prompt = cleaned
                    history_msgs = (
                        [
                            {"role": m.role, "content": m.content}
                            for m in prior_rows[-6:]
                            if m.role in {"user", "assistant"} and m.content.strip()
                        ]
                        + [{"role": "user", "content": cleaned}]
                        if prior_rows and len(plan) == 1
                        else None
                    )

                (
                    result,
                    used_model,
                    fallback_used,
                    fallback_from,
                    primary_error,
                    latency_ms,
                    credential_source,
                ) = await self._dispatch_with_fallback(
                    decision=decision,
                    models_by_id=models_by_id,
                    prompt=step_prompt,
                    system_prompt=step.instructions,
                    history_messages=history_msgs,
                )

                in_tok = result.usage.input_tokens
                out_tok = result.usage.output_tokens
                provider_usd, step_credits = calculate_model_cost(
                    used_model, in_tok, out_tok, is_mock=result.is_mock
                )

                if in_tok is not None:
                    total_in += in_tok
                if out_tok is not None:
                    total_out += out_tok
                total_credits += step_credits
                any_mock = any_mock or result.is_mock
                any_fallback = any_fallback or fallback_used
                selected_summary_models.append(used_model.name)
                prior_outputs.append((step.title, result.text))
                final_output = result.text

                step_traces.append(
                    {
                        "step_id": step.step_id,
                        "step_index": step_index + 1,
                        "title": step.title,
                        "task_type": step.task_type.value,
                        "selected_model_id": used_model.id,
                        "selected_model_name": used_model.name,
                        "provider_key": used_model.provider_key,
                        "model_identifier": used_model.model_id,
                        "credential_source": credential_source,
                        "selection_reason": decision.explanation,
                        "fallback_used": fallback_used,
                        "fallback_from": fallback_from,
                        "primary_error": primary_error,
                        "duration_ms": latency_ms,
                        "input_tokens": in_tok,
                        "output_tokens": out_tok,
                        "estimated_provider_cost_usd": provider_usd,
                        "estimated_credits": step_credits,
                        "is_mock": result.is_mock,
                        "output_preview": result.text[:600],
                    }
                )

                record_usage(
                    self.db,
                    user_id=self.user_id,
                    source_type="chat",
                    source_id=assistant_id,
                    provider_key=used_model.provider_key if not result.is_mock else "mock",
                    model_id=used_model.model_id,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    estimated_provider_cost_usd=provider_usd,
                    estimated_credits=step_credits,
                    credits_charged=step_credits,
                    is_finalized=True,
                )

            if len(plan) > 1 and prior_outputs:
                # Present final synthesis cleanly while keeping step outputs inspectable in trace.
                final_output = prior_outputs[-1][1]

        except (ProviderError, ValueError) as exc:
            error_message = str(exc)

        if error_message:
            if total_credits > 0:
                total_credits = settle_reservation(
                    self.db,
                    self.user_id,
                    reservation=reservation,
                    actual_credits=total_credits,
                    reference_type="chat_message",
                    reference_id=assistant_id,
                    idempotency_key=f"settle:chat:{assistant_id}",
                    description="Partial settlement for completed chat steps prior to failure",
                )
            else:
                release_reservation(
                    self.db,
                    self.user_id,
                    reservation=reservation,
                    reference_type="chat_message",
                    reference_id=assistant_id,
                    idempotency_key=f"refund:chat:{assistant_id}",
                    description="Full refund for failed Chat Mode execution",
                )
        else:
            total_credits = settle_reservation(
                self.db,
                self.user_id,
                reservation=reservation,
                actual_credits=total_credits,
                reference_type="chat_message",
                reference_id=assistant_id,
                idempotency_key=f"settle:chat:{assistant_id}",
                description=f"Settle Chat Mode credits ({len(step_traces)} step(s))",
            )

        total_duration_ms = int((perf_counter() - total_started) * 1000)
        status = "failed" if error_message else "succeeded"
        validation = validate_response(final_output, expected_steps=len(step_traces)) if not error_message else {
            "passed": False,
            "checks": [{"name": "execution_succeeded", "passed": False}],
        }

        strategy = "multi_step" if len(plan) > 1 else "single_step"
        routing_payload = {
            "task_type": understanding.task_type.value,
            "complexity": understanding.complexity.value,
            "confidence": understanding.confidence,
            "secondary_tasks": [t.value for t in understanding.secondary_tasks],
            "strategy": strategy,
            "preference": preference.value,
            "selected_models": selected_summary_models,
            "primary_model": selected_summary_models[0] if selected_summary_models else None,
            "selection_reason": (
                primary_decision.explanation
                if primary_decision
                else "No eligible models were available."
            ),
            "fallback_used": any_fallback,
            "notes": understanding.notes,
        }

        trace_payload = {
            "strategy": strategy,
            "steps": step_traces,
            "validation": validation,
            "is_mock": any_mock if step_traces else (settings.provider_mode == "mock" and configured_providers is None),
            "total_duration_ms": total_duration_ms,
            "total_tokens_in": total_in,
            "total_tokens_out": total_out,
            "estimated_credits": total_credits,
        }

        assistant_msg = ChatMessageRow(
            id=assistant_id,
            session_id=session_row.id,
            user_id=self.user_id,
            role="assistant",
            content=final_output,
            preference=preference.value,
            status=status,
            error=error_message,
            routing_decision=routing_payload,
            execution_trace=trace_payload,
            tokens_in=None if any_mock else total_in,
            tokens_out=None if any_mock else total_out,
            credits_used=total_credits,
            latency_ms=total_duration_ms,
        )
        self.db.add(assistant_msg)
        session_row.updated_at = _utcnow()
        self.db.commit()
        self.db.refresh(user_msg)
        self.db.refresh(assistant_msg)
        return user_msg, assistant_msg

    async def stream_message(
        self,
        session_row: ChatSessionRow,
        content: str,
        preference: Preference,
    ):
        """Yield incremental SSE events while executing single- or multi-step Chat orchestration."""
        cleaned = content.strip()
        prior_rows = self.db.scalars(
            select(ChatMessageRow)
            .where(
                ChatMessageRow.session_id == session_row.id,
                ChatMessageRow.status == "succeeded",
            )
            .order_by(ChatMessageRow.created_at.asc())
        ).all()
        recent_context = [f"{m.role}: {m.content[:400]}" for m in prior_rows[-6:]]
        understanding = understand_task(cleaned, context_messages=recent_context)
        plan = build_execution_plan(understanding, cleaned)

        _, _, user_plan = ensure_user_billing(self.db, self.user_id)
        all_models = models_for_user(self.db, self.user_id)
        models = [m for m in all_models if is_model_allowed_for_plan(user_plan, m)]
        models_by_id = {m.id: m for m in models}
        configured_providers = self._configured_providers()

        reserved_estimate = 0
        for step in plan:
            step_u = TaskUnderstanding(
                task_type=step.task_type,
                complexity=understanding.complexity,
                requires_multi_step=understanding.requires_multi_step,
                secondary_tasks=understanding.secondary_tasks,
                confidence=understanding.confidence,
            )
            preview = route_models(models, preference, step_u, configured_providers=configured_providers)
            chosen = models_by_id.get(preview.selected_model_registry_id or "")
            reserved_estimate += max(1, chosen.cost_tier) if chosen else 1

        assistant_id = str(uuid4())
        reservation = reserve_credits(
            self.db,
            self.user_id,
            amount=reserved_estimate,
            reference_type="chat_message",
            reference_id=assistant_id,
            idempotency_key=f"reserve:chat:{assistant_id}",
            description=f"Reserve credits for Chat Mode ({len(plan)} step(s))",
        )

        user_msg = ChatMessageRow(
            id=str(uuid4()),
            session_id=session_row.id,
            user_id=self.user_id,
            role="user",
            content=cleaned,
            preference=preference.value,
            status="succeeded",
        )
        self.db.add(user_msg)
        if not prior_rows and session_row.title in {"New conversation", "Untitled chat", ""}:
            session_row.title = _auto_title(cleaned)
        session_row.updated_at = _utcnow()
        self.db.commit()
        self.db.refresh(user_msg)

        yield ("user_saved", {"user_message_id": user_msg.id})

        total_started = perf_counter()
        step_traces: list[dict] = []
        prior_outputs: list[tuple[str, str]] = []
        total_in = 0
        total_out = 0
        total_credits = 0
        any_mock = False
        any_fallback = False
        final_output = ""
        error_message: str | None = None
        selected_summary_models: list[str] = []
        primary_decision: ModelRoutingDecision | None = None

        try:
            for step_index, step in enumerate(plan):
                step_understanding = TaskUnderstanding(
                    task_type=step.task_type,
                    complexity=understanding.complexity,
                    requires_multi_step=understanding.requires_multi_step,
                    secondary_tasks=understanding.secondary_tasks,
                    confidence=understanding.confidence,
                    notes=understanding.notes,
                )
                decision = route_models(
                    models,
                    preference,
                    step_understanding,
                    configured_providers=configured_providers,
                )
                if primary_decision is None:
                    primary_decision = decision

                if prior_outputs:
                    upstream_block = "\n\n".join(
                        f"## Upstream Output — {title}\n{text}" for title, text in prior_outputs
                    )
                    step_prompt = (
                        f"User goal:\n{cleaned}\n\n"
                        f"Prior step outputs to build upon:\n{upstream_block}\n\n"
                        f"Your current step ({step.title}): produce the next output using the context above."
                    )
                    history_msgs = None
                else:
                    step_prompt = cleaned
                    history_msgs = (
                        [
                            {"role": m.role, "content": m.content}
                            for m in prior_rows[-6:]
                            if m.role in {"user", "assistant"} and m.content.strip()
                        ]
                        + [{"role": "user", "content": cleaned}]
                        if prior_rows and len(plan) == 1
                        else None
                    )

                ranked = list(decision.ranked_model_ids[:3])
                if not ranked:
                    raise ProviderError("No eligible models are available for this step.")
                chosen_model = models_by_id[ranked[0]]
                is_final_step = step_index == len(plan) - 1
                yield (
                    "step_start",
                    {
                        "step_index": step_index + 1,
                        "total_steps": len(plan),
                        "title": step.title,
                        "model_name": chosen_model.name,
                        "provider_key": chosen_model.provider_key,
                    },
                )

                adapter, credential_source = self._resolve_adapter(chosen_model.provider_key)
                if is_final_step and hasattr(adapter, "stream"):
                    started = perf_counter()
                    chunks: list[str] = []
                    stream_err: ProviderError | None = None
                    try:
                        req = CompletionRequest(
                            prompt=step_prompt,
                            model_id=chosen_model.model_id,
                            capability_name=chosen_model.name,
                            system_prompt=step.instructions,
                            temperature=0.3,
                            max_output_tokens=2048,
                            messages=history_msgs,
                        )
                        async for piece in adapter.stream(req):
                            chunks.append(piece)
                            yield ("delta", {"text": piece})
                        full_text = "".join(chunks).strip()
                        if not full_text:
                            raise ProviderError("Model stream ended with empty text.")
                        result = CompletionResult(
                            text=full_text,
                            reported_model_id=chosen_model.model_id,
                            is_mock=(credential_source == "mock"),
                        )
                        used_model = chosen_model
                        fallback_used = False
                        fallback_from = None
                        primary_error = None
                        latency_ms = int((perf_counter() - started) * 1000)
                    except (ProviderError, TimeoutError) as exc:
                        stream_err = exc if isinstance(exc, ProviderError) else ProviderError("Provider stream timed out.")
                    if stream_err is not None:
                        if chunks:
                            raise stream_err
                        (
                            result,
                            used_model,
                            fallback_used,
                            fallback_from,
                            primary_error,
                            latency_ms,
                            credential_source,
                        ) = await self._dispatch_with_fallback(
                            decision=decision,
                            models_by_id=models_by_id,
                            prompt=step_prompt,
                            system_prompt=step.instructions,
                            history_messages=history_msgs,
                        )
                        yield ("delta", {"text": result.text})
                else:
                    (
                        result,
                        used_model,
                        fallback_used,
                        fallback_from,
                        primary_error,
                        latency_ms,
                        credential_source,
                    ) = await self._dispatch_with_fallback(
                        decision=decision,
                        models_by_id=models_by_id,
                        prompt=step_prompt,
                        system_prompt=step.instructions,
                        history_messages=history_msgs,
                    )
                    if is_final_step:
                        yield ("delta", {"text": result.text})

                in_tok = result.usage.input_tokens
                out_tok = result.usage.output_tokens
                provider_usd, step_credits = calculate_model_cost(
                    used_model, in_tok, out_tok, is_mock=result.is_mock
                )
                if in_tok is not None:
                    total_in += in_tok
                if out_tok is not None:
                    total_out += out_tok
                total_credits += step_credits
                any_mock = any_mock or result.is_mock
                any_fallback = any_fallback or fallback_used
                selected_summary_models.append(used_model.name)
                prior_outputs.append((step.title, result.text))
                final_output = result.text

                step_traces.append(
                    {
                        "step_id": step.step_id,
                        "step_index": step_index + 1,
                        "title": step.title,
                        "task_type": step.task_type.value,
                        "selected_model_id": used_model.id,
                        "selected_model_name": used_model.name,
                        "provider_key": used_model.provider_key,
                        "model_identifier": used_model.model_id,
                        "credential_source": credential_source,
                        "selection_reason": decision.explanation,
                        "fallback_used": fallback_used,
                        "fallback_from": fallback_from,
                        "primary_error": primary_error,
                        "duration_ms": latency_ms,
                        "input_tokens": in_tok,
                        "output_tokens": out_tok,
                        "estimated_provider_cost_usd": provider_usd,
                        "estimated_credits": step_credits,
                        "is_mock": result.is_mock,
                        "output_preview": result.text[:600],
                    }
                )
                record_usage(
                    self.db,
                    user_id=self.user_id,
                    source_type="chat",
                    source_id=assistant_id,
                    provider_key=used_model.provider_key if not result.is_mock else "mock",
                    model_id=used_model.model_id,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    estimated_provider_cost_usd=provider_usd,
                    estimated_credits=step_credits,
                    credits_charged=step_credits,
                    is_finalized=True,
                )
        except (ProviderError, ValueError) as exc:
            error_message = str(exc)

        if error_message:
            if total_credits > 0:
                total_credits = settle_reservation(
                    self.db,
                    self.user_id,
                    reservation=reservation,
                    actual_credits=total_credits,
                    reference_type="chat_message",
                    reference_id=assistant_id,
                    idempotency_key=f"settle:chat:{assistant_id}",
                    description="Partial settlement for completed chat steps prior to failure",
                )
            else:
                release_reservation(
                    self.db,
                    self.user_id,
                    reservation=reservation,
                    reference_type="chat_message",
                    reference_id=assistant_id,
                    idempotency_key=f"refund:chat:{assistant_id}",
                    description="Full refund for failed Chat Mode execution",
                )
        else:
            total_credits = settle_reservation(
                self.db,
                self.user_id,
                reservation=reservation,
                actual_credits=total_credits,
                reference_type="chat_message",
                reference_id=assistant_id,
                idempotency_key=f"settle:chat:{assistant_id}",
                description=f"Settle Chat Mode credits ({len(step_traces)} step(s))",
            )

        total_duration_ms = int((perf_counter() - total_started) * 1000)
        status = "failed" if error_message else "succeeded"
        validation = validate_response(final_output, expected_steps=len(step_traces)) if not error_message else {
            "passed": False,
            "checks": [{"name": "execution_succeeded", "passed": False}],
        }
        strategy = "multi_step" if len(plan) > 1 else "single_step"
        assistant_msg = ChatMessageRow(
            id=assistant_id,
            session_id=session_row.id,
            user_id=self.user_id,
            role="assistant",
            content=final_output,
            preference=preference.value,
            status=status,
            error=error_message,
            routing_decision={
                "task_type": understanding.task_type.value,
                "complexity": understanding.complexity.value,
                "confidence": understanding.confidence,
                "secondary_tasks": [t.value for t in understanding.secondary_tasks],
                "strategy": strategy,
                "preference": preference.value,
                "selected_models": selected_summary_models,
                "primary_model": selected_summary_models[0] if selected_summary_models else None,
                "selection_reason": primary_decision.explanation if primary_decision else "No eligible models.",
                "fallback_used": any_fallback,
                "notes": understanding.notes,
            },
            execution_trace={
                "strategy": strategy,
                "steps": step_traces,
                "validation": validation,
                "is_mock": any_mock if step_traces else (settings.provider_mode == "mock" and configured_providers is None),
                "total_duration_ms": total_duration_ms,
                "total_tokens_in": total_in,
                "total_tokens_out": total_out,
                "estimated_credits": total_credits,
            },
            tokens_in=None if any_mock else total_in,
            tokens_out=None if any_mock else total_out,
            credits_used=total_credits,
            latency_ms=total_duration_ms,
        )
        self.db.add(assistant_msg)
        session_row.updated_at = _utcnow()
        self.db.commit()
        self.db.refresh(session_row)
        self.db.refresh(assistant_msg)
        yield ("done", {"session": session_row, "user_message": user_msg, "assistant_message": assistant_msg})
