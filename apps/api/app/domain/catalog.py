"""Sourced catalog facts and dev-only calibration, separate from legacy tiers."""
import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class Source(Frozen):
    url: HttpUrl
    retrieved_at: date
    fields: tuple[str, ...]

    @model_validator(mode="after")
    def check_date(self):
        if self.retrieved_at > date.today():
            raise ValueError("Source retrieval date cannot be in the future")
        return self


class Measurement(Frozen):
    mode: Literal["mock", "live"] = "live"
    accuracy: float = Field(ge=0, le=1)
    n: int = Field(gt=0)
    median_latency_ms: float = Field(ge=0)
    split: Literal["dev"] = "dev"
    run_id: str = Field(min_length=1)
    configuration_hash: str = Field(min_length=1)


class ModelFacts(Frozen):
    capability_id: str
    provider_key: str
    model_id: str
    context_tokens: int | None = Field(default=None, gt=0)
    max_output_tokens: int | None = Field(default=None, gt=0)
    input_per_million: float | None = Field(default=None, ge=0)
    output_per_million: float | None = Field(default=None, ge=0)
    json_mode: bool | None = None
    trains_on_data: bool | None = None
    cost_scope: Literal["hosted_list_price", "local_api_charge"] = "hosted_list_price"
    sources: tuple[Source, ...] = ()
    last_verified: date | None = None
    measurements: dict[str, Measurement] = Field(default_factory=dict)

    @model_validator(mode="after")
    def require_provenance(self):
        known = [name for name in ("context_tokens", "max_output_tokens", "input_per_million", "output_per_million", "json_mode", "trains_on_data") if getattr(self, name) is not None]
        cited = {field for source in self.sources for field in source.fields}
        if set(known) - cited:
            raise ValueError("Every known fact requires a source naming that field")
        if known and self.last_verified is None:
            raise ValueError("Verified facts require last_verified")
        if self.last_verified and self.last_verified > date.today():
            raise ValueError("last_verified cannot be in the future")
        return self

    def estimate(self, inputs: int | None, outputs: int | None) -> float | None:
        if inputs is None or outputs is None or self.input_per_million is None or self.output_per_million is None:
            return None
        return (inputs * self.input_per_million + outputs * self.output_per_million) / 1_000_000

    def stale(self, today: date | None = None) -> bool:
        return self.last_verified is None or ((today or date.today()) - self.last_verified).days > 90


class FactsCatalog(Frozen):
    version: Literal["facts-v1"] = "facts-v1"
    models: tuple[ModelFacts, ...] = ()

    @model_validator(mode="after")
    def unique(self):
        if len({m.capability_id for m in self.models}) != len(self.models):
            raise ValueError("Duplicate catalog capability IDs")
        return self

    @property
    def revision(self):
        return digest(self.model_dump(mode="json"))


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def load_facts(path: str = "") -> FactsCatalog:
    return FactsCatalog.model_validate_json(Path(path).read_text()) if path else FactsCatalog()


def facts_for(capability, catalog: FactsCatalog) -> ModelFacts:
    found = next((m for m in catalog.models if m.capability_id == capability.id), None)
    if found and (found.provider_key, found.model_id) != (capability.provider_key, capability.model_id):
        raise ValueError(f"Catalog identity mismatch for {capability.id}")
    return found or ModelFacts(capability_id=capability.id, provider_key=capability.provider_key, model_id=capability.model_id)
