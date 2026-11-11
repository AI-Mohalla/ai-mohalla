from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

_REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_REPO_ROOT / "apps/api/.env", _REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Overridden by repo-root `.env` (Supabase Postgres in local setup).
    database_url: str = "sqlite+pysqlite:///./mohalla.db"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    mohalla_fast_model: str = "gpt-4o-mini"
    mohalla_strong_model: str = "gpt-4o"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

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
