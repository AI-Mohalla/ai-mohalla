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
