from datetime import datetime, timedelta, timezone

from app.api.auth import COOKIE, token_digest
from app.persistence import database as persistence
from app.persistence.models import RunRow, SessionRow, UserRow

CREDS = {"email": "person@example.com", "password": "a long unique test password"}


def test_account_lifecycle_and_session_revocation(client):
    client.cookies.clear()
    assert client.get("/v1/auth/me").status_code == 401
    r = client.post("/v1/auth/signup", json=CREDS)
    assert r.status_code == 201
    assert "httponly" in r.headers["set-cookie"].lower()
    assert "samesite=lax" in r.headers["set-cookie"].lower()
    assert r.headers["cache-control"] == "no-store"
    user_id = r.json()["id"]
    token = client.cookies.get(COOKIE)
    with persistence.SessionLocal() as db:
        assert db.get(UserRow, user_id).password_hash != CREDS["password"]
        assert db.get(SessionRow, token_digest(token)) is not None
    run = client.post("/v1/runs", json={"goal": "Explain gravity"})
    assert run.status_code == 200
    with persistence.SessionLocal() as db:
        assert db.get(RunRow, run.json()["run_id"]).user_id == user_id
    assert client.post("/v1/auth/logout", json={}).status_code == 204
    client.cookies.set(COOKIE, token)
    assert client.get("/v1/auth/me").status_code == 401
    client.cookies.clear()
    assert client.post("/v1/auth/login", json=CREDS).status_code == 200
    assert client.get("/v1/auth/me").json()["email"] == CREDS["email"]


def test_reject_invalid_credentials_and_duplicate_signup(client):
    assert client.post("/v1/auth/signup", json=CREDS).status_code == 201
    assert client.post("/v1/auth/signup", json={**CREDS, "email": " PERSON@EXAMPLE.COM "}).status_code == 409
    assert client.post("/v1/auth/login", json={**CREDS, "password": "incorrect password"}).status_code == 401
    assert client.post("/v1/auth/login", json={**CREDS, "email": "missing@example.com"}).status_code == 401
    r = client.post("/v1/auth/signup", json={"email": "bad", "password": "secret"})
    assert r.status_code == 422
    assert "secret" not in r.text


def test_expired_and_missing_sessions_cannot_submit(client):
    with persistence.SessionLocal() as db:
        row = db.get(SessionRow, token_digest(client.cookies.get(COOKIE)))
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    assert client.get("/v1/auth/me").status_code == 401
    assert client.post("/v1/runs", json={"goal": "Explain gravity"}).status_code == 401
    client.cookies.clear()
    assert client.post("/v1/runs", json={"goal": "Explain gravity"}).status_code == 401


def test_csrf_and_throttling(client):
    assert client.post("/v1/auth/login", json=CREDS, headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.post("/v1/auth/logout", data={}).status_code == 415
    assert client.post("/v1/auth/logout", json={}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    for _ in range(9):
        assert client.post("/v1/auth/login", json=CREDS).status_code == 401
    assert client.post("/v1/auth/login", json=CREDS).status_code == 429


def test_login_rotates_session(client):
    old = client.cookies.get(COOKIE)
    assert client.post("/v1/auth/login", json={"email": "fixture@example.com", "password": "fixture-test-password"}).status_code == 200
    assert old != client.cookies.get(COOKIE)
    with persistence.SessionLocal() as db:
        assert db.get(SessionRow, token_digest(old)) is None
