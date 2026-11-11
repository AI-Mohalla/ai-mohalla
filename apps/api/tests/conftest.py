import os
from collections.abc import Generator

# Set these before importing application modules. Tests must never use local secrets.
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["OPENAI_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import settings
from app.persistence import database as persistence
from app.persistence.database import get_session


@pytest.fixture(autouse=True)
def mock_provider_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "openai_api_key", "")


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
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        persistence.engine.dispose()
