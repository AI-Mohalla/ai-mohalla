from io import StringIO
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from app.config import settings
from app.persistence.database import Base
from app.persistence import models  # noqa: F401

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
        assert {
            "capabilities",
            "runs",
            "subscription_plans",
            "user_subscriptions",
            "credit_balances",
            "usage_records",
            "model_registry",
            "chat_sessions",
            "chat_messages",
            "workflows",
            "workflow_versions",
            "workflow_nodes",
            "workflow_edges",
            "workflow_executions",
            "node_executions",
            "execution_logs",
            "credit_transactions",
            "credit_packs",
            "payment_records",
            "webhook_events",
            "workflow_templates",
            "user_provider_configs",
            "provider_quotas",
            "routing_settings",
            "execution_attempts",
        }.issubset(inspect(engine).get_table_names())
        command.check(config)
        command.downgrade(config, "base")
        assert "runs" not in inspect(engine).get_table_names()
        assert "workflows" not in inspect(engine).get_table_names()
        assert "payment_records" not in inspect(engine).get_table_names()
        assert "workflow_templates" not in inspect(engine).get_table_names()
        assert "user_provider_configs" not in inspect(engine).get_table_names()
        assert "provider_quotas" not in inspect(engine).get_table_names()
        assert "routing_settings" not in inspect(engine).get_table_names()
        assert "execution_attempts" not in inspect(engine).get_table_names()
        command.upgrade(config, "head")
        assert "runs" in inspect(engine).get_table_names()
        assert "workflows" in inspect(engine).get_table_names()
        assert "payment_records" in inspect(engine).get_table_names()
        assert "workflow_templates" in inspect(engine).get_table_names()
        assert "user_provider_configs" in inspect(engine).get_table_names()
        assert "provider_quotas" in inspect(engine).get_table_names()
        assert "routing_settings" in inspect(engine).get_table_names()
        assert "execution_attempts" in inspect(engine).get_table_names()
    finally:
        engine.dispose()


def test_offline_migrations_accept_encoded_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "database_url", "postgresql://user:p%40ss%25word@db.example.supabase.co/postgres")
    config = migration_config()
    config.output_buffer = StringIO()
    command.upgrade(config, "head", sql=True)
    assert "CREATE TABLE capabilities" in config.output_buffer.getvalue()


def test_upgrade_from_legacy_routing_revision_0005(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{tmp_path / 'legacy-routing.db'}"
    monkeypatch.setattr(settings, "database_url", url)
    config = migration_config()
    command.upgrade(config, "0004")
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            for name in ("routing_settings", "execution_attempts", "provider_quotas"):
                Base.metadata.tables[name].create(connection)
            connection.execute(Base.metadata.tables["users"].insert().values(
                id="legacy-user", email="legacy@example.com", password_hash="test-hash"))
        command.stamp(config, "0005")

        command.upgrade(config, "head")
        command.check(config)
        with engine.connect() as connection:
            assert MigrationContext.configure(connection).get_current_revision() == "0012"
            assert connection.exec_driver_sql("SELECT id FROM users").scalar_one() == "legacy-user"
    finally:
        engine.dispose()


@pytest.mark.parametrize("all_tables", [False, True])
@pytest.mark.parametrize("active_owner_exists", [False, True])
def test_adopt_startup_tables_preserves_data(tmp_path, monkeypatch, all_tables, active_owner_exists):
    from datetime import datetime, timezone

    url = f"sqlite+pysqlite:///{tmp_path / 'startup.db'}"
    monkeypatch.setattr(settings, "database_url", url)
    config = migration_config()
    command.upgrade(config, "0002")
    engine = create_engine(url)
    try:
        if all_tables:
            Base.metadata.create_all(engine)
        else:
            Base.metadata.tables["experiments"].create(engine)
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP INDEX ix_experiments_user_id")
            if active_owner_exists:
                connection.exec_driver_sql("ALTER TABLE runs ADD COLUMN active_owner VARCHAR(36)")
                connection.exec_driver_sql("CREATE UNIQUE INDEX uq_runs_active_owner ON runs (active_owner)")
            connection.execute(Base.metadata.tables["users"].insert().values(
                id="existing-user", email="existing@example.com", password_hash="test-hash"))
            connection.execute(Base.metadata.tables["experiments"].insert().values(
                id="existing-experiment", user_id="existing-user", goal="Preserve this task",
                config={}, deadline=datetime.now(timezone.utc)))
        command.upgrade(config, "head")
        command.check(config)
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT goal FROM experiments").scalar_one() == "Preserve this task"
            assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "0012"
    finally:
        engine.dispose()


def test_adoption_rejects_incompatible_existing_table(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{tmp_path / 'incompatible.db'}"
    monkeypatch.setattr(settings, "database_url", url)
    config = migration_config()
    command.upgrade(config, "0002")
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE experiments (id VARCHAR(36) PRIMARY KEY)")
            connection.exec_driver_sql("INSERT INTO experiments (id) VALUES ('keep-me')")
        with pytest.raises(RuntimeError, match="incompatible columns in experiments"):
            command.upgrade(config, "head")
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT id FROM experiments").scalar_one() == "keep-me"
            assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "0002"
    finally:
        engine.dispose()
