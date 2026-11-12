"""Immutable, credential-free metadata snapshots for one routing operation."""
import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.models import Capability


class CapabilitySnapshot(Capability):
    model_config = ConfigDict(frozen=True)
    supported_tasks: tuple[str, ...]


def _revision(entries: tuple[CapabilitySnapshot, ...]) -> str:
    document = {"schema_version": "catalog-v1", "capabilities": [item.model_dump(mode="json") for item in entries]}
    digest = hashlib.sha256(json.dumps(document, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return f"sha256:{digest}"


class RegistrySnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)
    schema_version: Literal["catalog-v1"] = "catalog-v1"
    revision: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    evidence_source: Literal["configured_tiers"] = "configured_tiers"
    capabilities: tuple[CapabilitySnapshot, ...]

    @model_validator(mode="after")
    def validate_revision(self) -> "RegistrySnapshot":
        ids = [item.id for item in self.capabilities]
        if ids != sorted(set(ids)):
            raise ValueError("Snapshot capabilities must have unique, ordered IDs.")
        if self.revision != _revision(self.capabilities):
            raise ValueError("Registry revision does not match its metadata.")
        return self


def build_registry_snapshot(capabilities: list[Capability]) -> RegistrySnapshot:
    if len({item.id for item in capabilities}) != len(capabilities):
        raise ValueError("Capability IDs must be unique in a registry snapshot.")
    entries = tuple(
        CapabilitySnapshot.model_validate({
            **item.model_dump(),
            "supported_tasks": sorted({task.strip().casefold() for task in item.supported_tasks}),
        })
        for item in sorted(capabilities, key=lambda entry: entry.id)
    )
    return RegistrySnapshot(revision=_revision(entries), capabilities=entries)
