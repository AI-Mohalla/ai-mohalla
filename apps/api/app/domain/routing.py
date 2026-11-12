"""Internal routing decisions; independent of HTTP, providers and persistence."""
from enum import StrEnum
from math import isclose

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.models import Preference, TaskType


class EligibilityFailure(StrEnum):
    UNAVAILABLE = "unavailable"
    UNSUPPORTED_TASK = "unsupported_task"


class ScoreBreakdown(BaseModel):
    """Weighted contributions; their sum is the final score, not a confidence."""

    model_config = ConfigDict(frozen=True)

    quality: float = Field(ge=0, le=1)
    cost: float = Field(ge=0, le=1)
    latency: float = Field(ge=0, le=1)


class CandidateEvaluation(BaseModel):
    model_config = ConfigDict(frozen=True)

    capability_id: str
    eligible: bool
    rejection_reasons: tuple[EligibilityFailure, ...] = ()
    score: float | None = Field(default=None, ge=0, le=1)
    breakdown: ScoreBreakdown | None = None

    @model_validator(mode="after")
    def validate_eligibility_and_score(self) -> "CandidateEvaluation":
        if self.eligible:
            if self.rejection_reasons or self.score is None or self.breakdown is None:
                raise ValueError("An eligible candidate requires a score/breakdown and no rejections.")
            if not isclose(self.score, sum(self.breakdown.model_dump().values()), abs_tol=1e-12):
                raise ValueError("Candidate score must equal the sum of its weighted contributions.")
        elif not self.rejection_reasons or self.score is not None or self.breakdown is not None:
            raise ValueError("An excluded candidate requires rejection reasons and cannot have a score.")
        return self


class RoutingDecision(BaseModel):
    model_config = ConfigDict(frozen=True)

    policy_version: str = Field(min_length=1)
    registry_revision: str | None = Field(default=None, pattern=r"^sha256:[0-9a-f]{64}$")
    task_type: TaskType
    preference: Preference
    selected_capability_id: str | None
    ranked_capability_ids: tuple[str, ...]
    candidates: tuple[CandidateEvaluation, ...]
    explanation: str

    @model_validator(mode="after")
    def validate_selection(self) -> "RoutingDecision":
        candidate_ids = [item.capability_id for item in self.candidates]
        eligible_ids = {item.capability_id for item in self.candidates if item.eligible}
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("Candidate IDs must be unique.")
        if len(self.ranked_capability_ids) != len(set(self.ranked_capability_ids)):
            raise ValueError("Ranked IDs must be unique.")
        if set(self.ranked_capability_ids) != eligible_ids:
            raise ValueError("The ranking must contain every eligible candidate and no excluded candidates.")
        expected = self.ranked_capability_ids[0] if self.ranked_capability_ids else None
        if self.selected_capability_id != expected:
            raise ValueError("Selection must be the first ranked candidate, or absent for an empty ranking.")
        return self
