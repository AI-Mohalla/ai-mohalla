from typing import Annotated
from datetime import datetime

from pydantic import BaseModel, StringConstraints, Field

from app.domain.models import Preference


class RunCreate(BaseModel):
    goal: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]
    preference: Preference = Preference.BALANCED


class TraceOut(BaseModel):
    capability_id: str
    capability_name: str
    selection_reason: str
    provider_key: str
    latency_ms: int
    cost_tier: int
    fallback_used: bool


class AssessmentOut(BaseModel):
    id: str
    kind: str
    value: dict
    version: str
    author_id: str
    created_at: datetime


class ExecutionOut(BaseModel):
    id: str
    ordinal: int
    configuration: dict
    status: str
    output: str
    error: str | None
    metadata: dict
    started_at: datetime | None
    finished_at: datetime | None
    assessments: list[AssessmentOut]
    attempts: list[dict] = Field(default_factory=list)


class RunOut(BaseModel):
    goal: str = ""
    preference: str = "balanced"
    created_at: datetime | None = None
    execution: ExecutionOut | None = None
    run_id: str
    status: str
    output: str
    error: str | None = None
    trace: TraceOut | None = None


class CapabilityOut(BaseModel):
    id: str
    name: str
    purpose: str
    supported_tasks: list[str]
    cost_tier: int
    latency_tier: int
    quality_tier: int
    available: bool


class RunSummary(BaseModel):
    run_id: str
    goal: str
    status: str
    created_at: datetime
    preview: str


class RunPage(BaseModel):
    items: list[RunSummary]
    next_cursor: str | None


class ComparisonSummary(BaseModel):
    id: str
    goal: str
    status: str
    created_at: datetime


class ComparisonOut(ComparisonSummary):
    config: dict
    cancel_requested: bool
    deadline: datetime
    lease_until: datetime | None
    executions: list[ExecutionOut]


class ComparisonPage(BaseModel):
    items: list[ComparisonSummary]
    next_cursor: str | None


class CandidateOut(BaseModel):
    id: str
    name: str
    model: str
    provider: str
    mode: str
    supported_settings: list[str]
    max_output_tokens: int


class CandidatePage(BaseModel):
    items: list[CandidateOut]
    mode: str


class SubscriptionPlanOut(BaseModel):
    id: str
    name: str
    description: str
    monthly_credits: int
    price_inr_paise: int
    features: list[str]
    limits: dict


class UserSubscriptionOut(BaseModel):
    id: str
    status: str
    gateway: str
    cancel_at_period_end: bool = False
    current_period_start: datetime
    current_period_end: datetime


class CreditBalanceOut(BaseModel):
    monthly_remaining: int
    purchased_remaining: int
    reserved_credits: int = 0
    total_remaining: int
    monthly_allowance: int
    last_reset_at: datetime


class UsageTotalsOut(BaseModel):
    total_runs: int
    total_comparisons: int
    total_input_tokens: int
    total_output_tokens: int
    total_credits_used: int


class UsageRecordOut(BaseModel):
    id: str
    source_type: str
    source_id: str
    provider_key: str
    model_id: str
    input_tokens: int | None
    output_tokens: int | None
    estimated_provider_cost_usd: float = 0.0
    estimated_credits: int = 0
    credits_charged: int
    is_finalized: bool
    created_at: datetime


class UsageRuntimeOut(BaseModel):
    provider_mode: str
    payment_mode: str


class UsageSummaryOut(BaseModel):
    plan: SubscriptionPlanOut
    subscription: UserSubscriptionOut
    credits: CreditBalanceOut
    usage: UsageTotalsOut
    recent_usage: list[UsageRecordOut]
    runtime: UsageRuntimeOut


class RuntimeStatusOut(BaseModel):
    app_env: str
    provider_mode: str
    payment_mode: str
    providers: dict[str, bool]
    workflow_limits: dict[str, int | float]
    payment_gateway_configured: bool


class ModelRegistryOut(BaseModel):
    id: str
    name: str
    provider_key: str
    model_id: str
    description: str
    supported_tasks: list[str]
    strengths: list[str]
    modalities: list[str]
    context_window: int
    supports_tools: bool
    input_cost_per_1m_usd: float
    output_cost_per_1m_usd: float
    avg_latency_ms: int
    quality_tier: int
    cost_tier: int
    latency_tier: int
    min_plan_tier: str
    available: bool
    provider_configured: bool
    credential_source: str = "mock"


class ChatSessionCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)] | None = None
    default_preference: Preference = Preference.BALANCED


class ChatSessionSummaryOut(BaseModel):
    id: str
    title: str
    default_preference: str
    created_at: datetime
    updated_at: datetime


class ChatMessageOut(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    preference: str
    status: str
    error: str | None = None
    routing_decision: dict | None = None
    execution_trace: dict | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    credits_used: int = 0
    latency_ms: int | None = None
    created_at: datetime


class ChatSessionDetailOut(ChatSessionSummaryOut):
    messages: list[ChatMessageOut]


class ChatTurnOut(BaseModel):
    session: ChatSessionSummaryOut
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
