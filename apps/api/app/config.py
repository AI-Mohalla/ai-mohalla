from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_REPO_ROOT / "apps/api/.env", _REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Overridden by repo-root `.env` (Supabase Postgres in local setup).
    database_url: str = Field(default="sqlite+pysqlite:///./mohalla.db", repr=False)
    app_env: Literal["development", "production"] = "development"
    provider_mode: Literal["mock", "live"] = "mock"
    payment_mode: Literal["sandbox", "live"] = "sandbox"
    provider_timeout_seconds: float = Field(default=60, gt=0, le=120)
    openai_api_key: str = Field(default="", repr=False)
    openai_base_url: str = Field(default="https://api.openai.com/v1", repr=False)
    anthropic_api_key: str = Field(default="", repr=False)
    anthropic_model: str = ""
    gemini_api_key: str = Field(default="", repr=False)
    gemini_model: str = DEFAULT_GEMINI_MODEL
    groq_api_key: str = Field(default="", repr=False)
    ollama_base_url: str = Field(default="http://127.0.0.1:11434", repr=False)
    credential_encryption_key: str = Field(default="", repr=False)
    mohalla_fast_model: str = "gpt-4o-mini"
    mohalla_strong_model: str = "gpt-4o"
    catalog_facts_path: str = ""
    provider_config_path: str = ""
    routing_policy: Literal["legacy_rules", "catalog_aware", "cheapest"] = "catalog_aware"
    razorpay_key_id: str = Field(default="", repr=False)
    razorpay_key_secret: str = Field(default="", repr=False)
    razorpay_webhook_secret: str = Field(default="", repr=False)
    workflow_max_iterations: int = Field(default=5, ge=1, le=20)
    workflow_max_execution_seconds: float = Field(default=300.0, gt=0, le=900)
    provider_rpm: int = Field(default=60, gt=0)
    provider_rpd: int = Field(default=1000, gt=0)
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    def validate_runtime(self) -> None:
        """Offline validation, before startup DB work and at adapter resolution."""
        if self.app_env == "production":
            if self.provider_mode != "live":
                raise ValueError("Production requires PROVIDER_MODE=live; mock execution is disabled.")
            if make_url(self.sqlalchemy_database_url).get_backend_name() != "postgresql":
                raise ValueError("Production requires a Postgres DATABASE_URL.")
        if self.payment_mode == "live":
            if not (
                self.razorpay_key_id.strip()
                and self.razorpay_key_secret.strip()
                and self.razorpay_webhook_secret.strip()
            ):
                raise ValueError(
                    "Live payment mode requires RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET, and RAZORPAY_WEBHOOK_SECRET."
                )
        if self.provider_mode == "live":
            if not (
                self.openai_api_key.strip()
                or self.anthropic_api_key.strip()
                or self.gemini_api_key.strip()
                or self.groq_api_key.strip()
                or self.provider_config_path
            ):
                raise ValueError(
                    "Live mode requires OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY, "
                    "GROQ_API_KEY, or PROVIDER_CONFIG_PATH."
                )
            try:
                url = urlsplit(self.openai_base_url)
                url.port
            except ValueError:
                raise ValueError("OPENAI_BASE_URL must be a valid HTTP(S) base URL.") from None
            if (
                url.scheme not in {"http", "https"} or not url.hostname
                or url.username is not None or url.password is not None
                or url.query or url.fragment
            ):
                raise ValueError("OPENAI_BASE_URL must be an HTTP(S) base URL without credentials, query or fragment.")
            if self.app_env == "production" and url.scheme != "https":
                raise ValueError("Production requires an HTTPS provider base URL.")

    @property
    def cors_origin_list(self) -> list[str]:
        return [part.strip() for part in self.cors_origins.split(",") if part.strip()]

    @property
    def sqlalchemy_database_url(self) -> str:
        url = make_url(self.database_url)
        if url.drivername in {"postgres", "postgresql"}:
            url = url.set(drivername="postgresql+psycopg")
        if url.get_backend_name() != "postgresql":
            return self.database_url
        host = (url.host or "").lower()
        if (
            url.get_backend_name() == "postgresql"
            and host.endswith((".supabase.com", ".supabase.co"))
            and "sslmode" not in url.query
        ):
            url = url.update_query_dict({"sslmode": "require"})
        return url.render_as_string(hide_password=False)


settings = Settings()
