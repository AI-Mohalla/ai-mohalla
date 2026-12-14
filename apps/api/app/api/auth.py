"""Database-backed, revocable browser sessions. Raw session tokens never enter storage."""
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from threading import Lock
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import APIKeyCookie
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.billing.service import ensure_user_billing
from app.config import settings
from app.persistence.database import get_session
from app.persistence.models import SessionRow, UserRow

COOKIE = "mohalla_session"
session_cookie = APIKeyCookie(name=COOKIE, auto_error=False)
SESSION_SECONDS = 60 * 60 * 24 * 7
_attempts: dict[str, tuple[float, int]] = {}
_attempt_lock = Lock()


def throttle(request: Request) -> None:
    # Per-worker protection; a shared edge limiter is required for multi-worker hosting.
    key = request.client.host if request.client else "unknown"
    now = monotonic()
    with _attempt_lock:
        for host, (started, _) in list(_attempts.items()):
            if now - started >= 60:
                del _attempts[host]
        started, count = _attempts.get(key, (now, 0))
        if count >= 10 or (key not in _attempts and len(_attempts) >= 10000):
            raise HTTPException(429, "Too many attempts. Try again in a minute.", headers={"Retry-After": "60"})
        _attempts[key] = (started, count + 1)


router_prefix = "/v1/auth"
auth_router = APIRouter(prefix=router_prefix, tags=["Authentication"])


class Credentials(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        local, sep, domain = value.partition("@")
        if not sep or not local or "." not in domain or "@" in domain or any(c.isspace() for c in value):
            raise ValueError("Enter a valid email address.")
        return value


class UserOut(BaseModel):
    id: str
    email: str


def trusted_write(request: Request) -> None:
    # Browser writes must be explicitly JSON and originate from our configured UI.
    # Non-browser API consumers can omit Origin but must still send JSON.
    origin = request.headers.get("origin")
    if origin and origin not in settings.cors_origin_list:
        raise HTTPException(403, "This origin is not allowed.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site requests are not allowed.")
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        raise HTTPException(415, "Send application/json.")


def password_digest(password: str, salt: str) -> str:
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=5).hex()


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(token: str | None = Depends(session_cookie), db: Session = Depends(get_session)) -> UserRow:
    session = db.get(SessionRow, token_digest(token)) if token else None
    if session is None or session.expires_at.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        raise HTTPException(401, "Please sign in to continue.")
    user = db.get(UserRow, session.user_id)
    if user is None:
        raise HTTPException(401, "Please sign in to continue.")
    return user


def start_session(request: Request, response: Response, db: Session, user: UserRow) -> UserOut:
    old_token = request.cookies.get(COOKIE)
    if old_token:
        db.execute(delete(SessionRow).where(SessionRow.token_hash == token_digest(old_token)))
    db.execute(delete(SessionRow).where(SessionRow.expires_at <= datetime.now(timezone.utc)))
    token = secrets.token_urlsafe(32)
    db.add(SessionRow(token_hash=token_digest(token), user_id=user.id,
                      expires_at=datetime.now(timezone.utc) + timedelta(seconds=SESSION_SECONDS)))
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
                        secure=settings.app_env == "production", samesite="lax", path="/")
    return UserOut(id=user.id, email=user.email)


@auth_router.post("/signup", response_model=UserOut, status_code=201, dependencies=[Depends(trusted_write), Depends(throttle)])
def signup(body: Credentials, request: Request, response: Response, db: Session = Depends(get_session)):
    salt = secrets.token_hex(16)
    user = UserRow(id=str(uuid.uuid4()), email=body.email,
                   password_hash=f"{salt}:{password_digest(body.password, salt)}")
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account could not be created with this email. Try signing in.") from None
    out = start_session(request, response, db, user)
    ensure_user_billing(db, user.id)
    return out


@auth_router.post("/login", response_model=UserOut, dependencies=[Depends(trusted_write), Depends(throttle)])
def login(body: Credentials, request: Request, response: Response, db: Session = Depends(get_session)):
    user = db.scalar(select(UserRow).where(UserRow.email == body.email))
    salt, expected = user.password_hash.split(":") if user else ("0" * 32, "0" * 128)
    actual = password_digest(body.password, salt)
    if not hmac.compare_digest(actual, expected) or user is None:
        raise HTTPException(401, "Email or password is incorrect.")
    return start_session(request, response, db, user)


@auth_router.get("/me", response_model=UserOut)
def me(response: Response, user: UserRow = Depends(current_user)):
    response.headers["Cache-Control"] = "no-store"
    return UserOut(id=user.id, email=user.email)


@auth_router.post("/logout", status_code=204, dependencies=[Depends(trusted_write)])
def logout(request: Request, response: Response, db: Session = Depends(get_session)):
    token = request.cookies.get(COOKIE)
    if token:
        db.execute(delete(SessionRow).where(SessionRow.token_hash == token_digest(token)))
        db.commit()
    response.delete_cookie(COOKIE, path="/", secure=settings.app_env == "production", httponly=True, samesite="lax")
    response.headers["Cache-Control"] = "no-store"
