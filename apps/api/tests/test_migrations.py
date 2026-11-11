from io import StringIO
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.config import settings

API_ROOT = Path(__file__).resolve().parents[1]


def migration_config() -> Config:
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "alembic"))
    return config


def test_migrations_round_trip_with_percent_in_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    url = f"sqlite+pysqlite:///{tmp_path / 'database%name.db'}"
    monkeypatch.setattr(settings, "database_url", url)
    config = migration_config()
    command.upgrade(config, "head")
    engine = create_engine(url)
    try:
        assert {"capabilities", "runs"}.issubset(inspect(engine).get_table_names())
        command.check(config)
        command.downgrade(config, "base")
        assert "runs" not in inspect(engine).get_table_names()
        command.upgrade(config, "head")
        assert "runs" in inspect(engine).get_table_names()
    finally:
        engine.dispose()


def test_offline_migrations_accept_encoded_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "database_url", "postgresql://user:p%40ss%25word@db.example.supabase.co/postgres")
    config = migration_config()
    config.output_buffer = StringIO()
    command.upgrade(config, "head", sql=True)
    assert "CREATE TABLE capabilities" in config.output_buffer.getvalue()
