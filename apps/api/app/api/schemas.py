from typing import Annotated

from pydantic import BaseModel, StringConstraints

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


class RunOut(BaseModel):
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
