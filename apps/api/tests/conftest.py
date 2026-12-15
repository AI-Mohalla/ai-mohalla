import os
from collections.abc import Generator

# Set these before importing application modules. Tests must never use local secrets.
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["OPENAI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["ANTHROPIC_MODEL"] = ""
os.environ["GROQ_API_KEY"] = ""
os.environ["APP_ENV"] = "development"
os.environ["PROVIDER_MODE"] = "mock"
os.environ["CATALOG_FACTS_PATH"] = ""
os.environ["PROVIDER_CONFIG_PATH"] = ""
os.environ["ROUTING_POLICY"] = "legacy_rules"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import settings
from app.persistence import database as persistence
from app.persistence.database import get_session


@pytest.fixture(autouse=True)
def mock_provider_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "openai_api_key", "")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "provider_mode", "mock")


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    persistence.init_engine("sqlite+pysqlite:///:memory:")

    from app.main import app

    def override_session() -> Generator[Session, None, None]:
        session = persistence.SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_session
    try:
        from app.api.auth import _attempts
        _attempts.clear()
        with TestClient(app) as test_client:
            response = test_client.post("/v1/auth/signup", json={"email": "fixture@example.com", "password": "fixture-test-password"})
            assert response.status_code == 201
            yield test_client
    finally:
        app.dependency_overrides.clear()
        persistence.engine.dispose()
