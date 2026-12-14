"""Workflow graph contracts shared across API, validation, and backend execution."""
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class WorkflowNodeType(StrEnum):
    INPUT = "input"
    AI_AGENT = "ai_agent"
    CONDITIONAL = "conditional"
    ROUTER = "router"
    HUMAN_APPROVAL = "human_approval"
    TOOL = "tool"
    UTILITY = "utility"
    OUTPUT = "output"


class NodePosition(BaseModel):
    x: float = 0.0
    y: float = 0.0


class WorkflowNodeSpec(BaseModel):
    model_config = ConfigDict(extra="allow")

    node_key: str = Field(min_length=1, max_length=64)
    node_type: WorkflowNodeType
    name: str = Field(min_length=1, max_length=255)
    config: dict[str, Any] = Field(default_factory=dict)
    input_mapping: dict[str, Any] = Field(default_factory=dict)
    output_mapping: dict[str, Any] = Field(default_factory=dict)
    position: NodePosition = Field(default_factory=NodePosition)


class WorkflowEdgeSpec(BaseModel):
    model_config = ConfigDict(extra="allow")

    edge_key: str = Field(min_length=1, max_length=64)
    source_node_key: str = Field(min_length=1, max_length=64)
    target_node_key: str = Field(min_length=1, max_length=64)
    source_handle: str | None = Field(default=None, max_length=64)
    target_handle: str | None = Field(default=None, max_length=64)
    condition: dict[str, Any] | None = None
    label: str | None = Field(default=None, max_length=128)


class WorkflowGraph(BaseModel):
    nodes: list[WorkflowNodeSpec] = Field(default_factory=list, max_length=100)
    edges: list[WorkflowEdgeSpec] = Field(default_factory=list, max_length=300)
    settings: dict[str, Any] = Field(default_factory=dict)


class ValidationIssue(BaseModel):
    level: Literal["error", "warning"] = "error"
    node_key: str | None = None
    message: str


class WorkflowValidationResult(BaseModel):
    valid: bool
    issues: list[ValidationIssue] = Field(default_factory=list)
    estimated_credits: int = 0
    estimated_min_credits: int = 0
    estimated_max_credits: int = 0
