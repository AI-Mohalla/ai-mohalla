"""BYOK provider credential vault, live inference validation, and local Ollama discovery."""
from datetime import datetime, timezone
from typing import Annotated, Any
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import current_user, trusted_write
from app.api.records import timestamp
from app.config import settings
from app.persistence.database import get_session
from app.persistence.models import UserProviderConfigRow, UserRow
from app.providers.base import ProviderError
from app.providers.crypto import decrypt_secret, encrypt_secret, mask_api_key
from app.providers.factory import (
    SUPPORTED_PROVIDERS,
    build_byok_adapter,
    server_api_key,
    user_provider_sources,
)
from app.providers.gemini import default_gemini_test_model
from app.providers.groq import DEFAULT_GROQ_MODEL
from app.providers.ollama import OllamaAdapter, validate_ollama_base_url

providers_router = APIRouter(prefix="/v1/providers", tags=["Providers & BYOK"])

_DEFAULT_MODELS: dict[str, str] = {
    "openai_compatible": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-20241022",
    "groq": DEFAULT_GROQ_MODEL,
    "ollama": "",
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _validate_remote_base_url(url: str) -> str:
    cleaned = url.strip().rstrip("/")
    parsed = urlsplit(cleaned)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Custom provider base URL must use HTTPS.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Base URL must not include credentials or query strings.")
    if parsed.hostname.lower().startswith("169.254."):
        raise ValueError("Metadata addresses are not permitted.")
    return cleaned


class CustomModelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)] | None = None


class ProviderConfigUpsertIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    api_key: str | None = Field(default=None, max_length=512)
    base_url: str | None = Field(default=None, max_length=512)
    custom_models: list[CustomModelIn] | None = Field(default=None, max_length=32)
    is_enabled: bool = True


class ProviderValidateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    api_key: str | None = Field(default=None, max_length=512)
    base_url: str | None = Field(default=None, max_length=512)
    test_model_id: str | None = Field(default=None, max_length=128)


def _assert_supported(provider_key: str) -> None:
    if provider_key not in SUPPORTED_PROVIDERS:
        raise HTTPException(404, f"Unsupported provider '{provider_key}'.")


def _check_base_url_override(provider_key: str, base_url: str | None) -> None:
    if provider_key == "groq" and base_url and base_url.strip():
        raise HTTPException(422, "Groq uses the official endpoint. Leave base_url blank.")


def _serialize_config(
    provider_key: str,
    row: UserProviderConfigRow | None,
    effective_sources: dict[str, str],
) -> dict[str, Any]:
    default_model = _DEFAULT_MODELS.get(provider_key, "")
    if provider_key == "gemini":
        default_model = default_gemini_test_model(row.base_url if row else None)
    return {
        "provider_key": provider_key,
        "has_byok_key": bool(row and row.key_hint),
        "key_hint": row.key_hint if row else None,
        "base_url": (row.base_url if row and row.base_url else (settings.ollama_base_url if provider_key == "ollama" else None)),
        "custom_models": list(row.custom_models) if row and row.custom_models else [],
        "is_enabled": row.is_enabled if row else False,
        "validation_status": row.validation_status if row else "unverified",
        "last_error": row.last_error if row else None,
        "last_validated_at": timestamp(row.last_validated_at) if row and row.last_validated_at else None,
        "server_configured": settings.provider_mode == "live" and bool(server_api_key(provider_key)),
        "effective_source": effective_sources.get(provider_key, "unconfigured"),
        "default_test_model": default_model,
    }


@providers_router.get("/configs")
def list_provider_configs(
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    rows = {
        row.provider_key: row
        for row in db.scalars(
            select(UserProviderConfigRow).where(UserProviderConfigRow.user_id == user.id)
        ).all()
    }
    sources = user_provider_sources(db, user.id)
    return {
        "provider_mode": settings.provider_mode,
        "providers": [_serialize_config(k, rows.get(k), sources) for k in SUPPORTED_PROVIDERS],
    }


@providers_router.put("/configs/{provider_key}", dependencies=[Depends(trusted_write)])
def upsert_provider_config(
    provider_key: str,
    body: ProviderConfigUpsertIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    _assert_supported(provider_key)
    _check_base_url_override(provider_key, body.base_url)
    row = db.scalar(
        select(UserProviderConfigRow).where(
            UserProviderConfigRow.user_id == user.id,
            UserProviderConfigRow.provider_key == provider_key,
        )
    )

    cleaned_url: str | None = row.base_url if row else None
    if body.base_url is not None:
        raw_url = body.base_url.strip()
        if not raw_url:
            cleaned_url = settings.ollama_base_url if provider_key == "ollama" else None
        else:
            try:
                cleaned_url = (
                    validate_ollama_base_url(raw_url)
                    if provider_key == "ollama"
                    else _validate_remote_base_url(raw_url)
                )
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
    elif provider_key == "ollama" and not cleaned_url:
        cleaned_url = settings.ollama_base_url

    now = _utcnow()
    if row is None:
        if provider_key != "ollama" and not (body.api_key and body.api_key.strip()):
            raise HTTPException(422, "An API key is required for this provider.")
        row = UserProviderConfigRow(
            id=str(uuid4()),
            user_id=user.id,
            provider_key=provider_key,
            base_url=cleaned_url,
            custom_models=(
                [{"model_id": m.model_id, "name": m.name or m.model_id} for m in body.custom_models]
                if body.custom_models is not None
                else []
            ),
            is_enabled=body.is_enabled,
            validation_status="unverified",
            created_at=now,
            updated_at=now,
        )
        if body.api_key and body.api_key.strip():
            raw_key = body.api_key.strip()
            row.api_key_encrypted = encrypt_secret(raw_key)
            row.key_hint = mask_api_key(raw_key)
        db.add(row)
    else:
        if body.api_key is not None and body.api_key.strip():
            raw_key = body.api_key.strip()
            row.api_key_encrypted = encrypt_secret(raw_key)
            row.key_hint = mask_api_key(raw_key)
            row.validation_status = "unverified"
        if body.base_url is not None:
            if row.base_url != cleaned_url:
                row.validation_status = "unverified"
            row.base_url = cleaned_url
        if body.custom_models is not None:
            row.custom_models = [
                {"model_id": m.model_id, "name": m.name or m.model_id}
                for m in body.custom_models
            ]
        row.is_enabled = body.is_enabled
        row.last_error = None
        row.updated_at = now

    db.commit()
    db.refresh(row)
    sources = user_provider_sources(db, user.id)
    return _serialize_config(provider_key, row, sources)


@providers_router.post("/configs/{provider_key}/validate", dependencies=[Depends(trusted_write)])
async def validate_provider_config(
    provider_key: str,
    body: ProviderValidateIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    _assert_supported(provider_key)
    _check_base_url_override(provider_key, body.base_url)
    row = db.scalar(
        select(UserProviderConfigRow).where(
            UserProviderConfigRow.user_id == user.id,
            UserProviderConfigRow.provider_key == provider_key,
        )
    )

    api_key = ""
    if body.api_key and body.api_key.strip():
        api_key = body.api_key.strip()
    elif row and row.api_key_encrypted:
        api_key = decrypt_secret(row.api_key_encrypted)
    elif settings.provider_mode == "live":
        api_key = server_api_key(provider_key)

    base_url = body.base_url.strip() if body.base_url and body.base_url.strip() else (row.base_url if row else None)
    if provider_key == "ollama":
        try:
            base_url = validate_ollama_base_url(base_url or settings.ollama_base_url)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    elif base_url:
        try:
            base_url = _validate_remote_base_url(base_url)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    if provider_key != "ollama" and not api_key.strip():
        raise HTTPException(422, "No API key provided or saved for this provider.")

    adapter = build_byok_adapter(provider_key, api_key=api_key, base_url=base_url)
    test_model = (body.test_model_id or "").strip() or None
    if provider_key == "ollama" and not test_model and row and row.custom_models:
        first = row.custom_models[0]
        test_model = str(first.get("model_id") if isinstance(first, dict) else first)

    try:
        probe = await adapter.validate_connection(model_id=test_model)
    except ProviderError as exc:
        if row is not None:
            row.validation_status = "failed"
            row.last_error = str(exc)
            row.updated_at = _utcnow()
            db.commit()
        raise HTTPException(502, str(exc)) from exc

    if row is not None:
        row.validation_status = "validated"
        row.last_error = None
        row.last_validated_at = _utcnow()
        row.updated_at = _utcnow()
        if provider_key == "ollama" and probe.get("discovered_models") and not row.custom_models:
            row.custom_models = [{"model_id": name, "name": name} for name in probe["discovered_models"]]
        db.commit()
        db.refresh(row)

    sources = user_provider_sources(db, user.id)
    return {
        "valid": True,
        "probe": probe,
        "config": _serialize_config(provider_key, row, sources),
    }


@providers_router.delete("/configs/{provider_key}", status_code=204, dependencies=[Depends(trusted_write)])
def delete_provider_config(
    provider_key: str,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> None:
    _assert_supported(provider_key)
    row = db.scalar(
        select(UserProviderConfigRow).where(
            UserProviderConfigRow.user_id == user.id,
            UserProviderConfigRow.provider_key == provider_key,
        )
    )
    if row is not None:
        db.delete(row)
        db.commit()


@providers_router.get("/ollama/models")
async def discover_ollama_models(
    base_url: str | None = Query(None, max_length=512),
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    row = db.scalar(
        select(UserProviderConfigRow).where(
            UserProviderConfigRow.user_id == user.id,
            UserProviderConfigRow.provider_key == "ollama",
        )
    )
    target = (base_url or (row.base_url if row else None) or settings.ollama_base_url).strip()
    try:
        validated = validate_ollama_base_url(target)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    adapter = OllamaAdapter(base_url=validated)
    try:
        discovered = await adapter.list_local_models()
    except ProviderError as exc:
        raise HTTPException(502, str(exc)) from exc
    return {"base_url": validated, "models": discovered}
