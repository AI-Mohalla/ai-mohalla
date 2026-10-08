from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


class Preference(StrEnum):
    QUALITY = "quality"
    SPEED = "speed"
    COST = "cost"
    BALANCED = "balanced"


class TaskType(StrEnum):
    EXPLAIN = "explain"
    SUMMARIZE = "summarize"
    CODE = "code"
    OTHER = "other"


class RunStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class Capability(BaseModel):
    id: str
    name: str
    purpose: str
    supported_tasks: list[str]
    cost_tier: int = Field(ge=1, le=3)
    latency_tier: int = Field(ge=1, le=3)
    quality_tier: int = Field(ge=1, le=3)
    provider_key: str
    model_id: str
    available: bool = True
    is_default: bool = False


class TaskUnderstanding(BaseModel):
    task_type: TaskType
    notes: str = ""


class Trace(BaseModel):
    capability_id: str
    capability_name: str
    selection_reason: str
    provider_key: str
    latency_ms: int
    cost_tier: int
    fallback_used: bool = False


class Run(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    goal: str
    preference: Preference
    status: RunStatus = RunStatus.SUCCEEDED
    output: str = ""
    error: str | None = None
    trace: Trace | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
