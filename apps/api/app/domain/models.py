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
    RESEARCH = "research"
    ARCHITECTURE = "architecture"
    ANALYSIS = "analysis"
    WRITING = "writing"
    OTHER = "other"


class ComplexityLevel(StrEnum):
    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"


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


class ModelSpec(BaseModel):
    """Centralized model registry metadata used by intelligent routing."""

    id: str
    name: str
    provider_key: str
    model_id: str
    description: str = ""
    supported_tasks: list[str]
    strengths: list[str] = Field(default_factory=list)
    modalities: list[str] = Field(default_factory=lambda: ["text"])
    context_window: int = Field(default=128_000, ge=1)
    supports_tools: bool = True
    input_cost_per_1m_usd: float = Field(default=0.0, ge=0.0)
    output_cost_per_1m_usd: float = Field(default=0.0, ge=0.0)
    avg_latency_ms: int = Field(default=1500, ge=1)
    quality_tier: int = Field(ge=1, le=3)
    cost_tier: int = Field(ge=1, le=3)
    latency_tier: int = Field(ge=1, le=3)
    min_plan_tier: str = "free"
    available: bool = True
    is_default: bool = False


class TaskUnderstanding(BaseModel):
    task_type: TaskType
    complexity: ComplexityLevel = ComplexityLevel.SIMPLE
    requires_multi_step: bool = False
    secondary_tasks: list[TaskType] = Field(default_factory=list)
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)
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
