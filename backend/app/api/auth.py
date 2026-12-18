import hmac
import logging
import re
import secrets
import smtplib
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas import Credentials, NewUser, Token, UserOut
from app.api.schemas import EMAIL
from app.api.security import DUMMY_HASH, create_token, current_user, hash_password, require_role, verify_password
from app.config import settings
from app.mailer import email_ready, send_code
from app.database.audit import audit
from app.database.models import LoginCode, User
from app.database.session import get_db

log = logging.getLogger("sentinel.auth")
router = APIRouter(prefix="/auth", tags=["auth"])
_code_requests: dict[str, deque] = defaultdict(deque)  # per address, in memory like the sign-in limiter above
_failures: dict[tuple, deque] = defaultdict(deque)  # shortcut: per-process; use a shared store with several workers


def _locked(key: tuple) -> bool:
    q, now = _failures[key], time.monotonic()
    while q and now - q[0] > 600:
        q.popleft()
    return len(q) >= settings.login_failures_per_10min


def _create(db: Session, email: str, password: str, role: str, by: int | None) -> User:
    user = User(email=email.lower(), password_hash=hash_password(password), role=role)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "That email is already registered")
    audit(db, "user.create", by, f"{user.email} as {role}")
    return user


@router.post("/bootstrap", response_model=UserOut, status_code=201)
def bootstrap(body: Credentials, db: Session = Depends(get_db)) -> User:
    """Create the first admin. Works only while no users exist, and only if the server allows it."""
    if not settings.bootstrap_enabled:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    if db.scalar(select(func.count()).select_from(User)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Already set up; an admin must create users")
    return _create(db, body.email, body.password, "admin", None)


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: NewUser, admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)) -> User:
    return _create(db, body.email, body.password, body.role, admin.id)


@router.post("/login", response_model=Token)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> Token:
    email = form.username.lower()
    key = (request.client.host if request.client else "?", email)
    if _locked(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed sign-ins; try again in a few minutes")
    user = db.scalar(select(User).where(User.email == email))
    # Always run one hash check and give one message, so neither timing nor wording reveals which emails exist.
    ok = verify_password(user.password_hash if user else DUMMY_HASH, form.password)
    if user is None or not ok:
        _failures[key].append(time.monotonic())
        # People sometimes type a password into the email box, so only a well-formed email is written to the log.
        audit(db, "login.failed", user.id if user else None, email if re.match(EMAIL, email) else "[not an email]")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password", {"WWW-Authenticate": "Bearer"})
    _failures.pop(key, None)
    audit(db, "login.ok", user.id)
    return Token(access_token=create_token(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)) -> User:
    return user


def ensure_admin(db: Session) -> bool:
    """For a public server: create the first admin from SENTINEL_ADMIN_EMAIL and SENTINEL_ADMIN_PASSWORD, once."""
    if not (settings.admin_email and settings.admin_password) or db.scalar(select(func.count()).select_from(User)):
        return False
    password = settings.admin_password.get_secret_value()
    if len(password) < 12 or not re.match(EMAIL, settings.admin_email):
        raise RuntimeError("SENTINEL_ADMIN_EMAIL must be an email and SENTINEL_ADMIN_PASSWORD at least 12 characters")
    _create(db, settings.admin_email, password, "admin", None)
    return True


# ---- sign-in by emailed code ----

class EmailStart(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=254)


class EmailVerify(EmailStart):
    code: str = Field(pattern=r"^\d{6}$")


def _hash(email: str, code: str) -> str:
    return hmac.new(settings.secret_key.encode(), f"{email}:{code}".encode(), "sha256").hexdigest()


def _utc(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=UTC)  # some databases hand back naive times


def _need_email_login() -> None:
    if not email_ready():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Email sign-in is not set up on this server")


@router.post("/email/start", status_code=202)
def email_start(body: EmailStart, request: Request, db: Session = Depends(get_db)) -> dict:
    """Sends a 6-digit code. The answer is the same whether or not the address already has an account."""
    _need_email_login()
    email, now = body.email.lower(), datetime.now(UTC)
    q = _code_requests[request.client.host if request.client else "?"]
    while q and time.monotonic() - q[0] > 3600:
        q.popleft()
    if len(q) >= settings.codes_per_hour_per_ip:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests from this address; try again later")
    recent = db.scalar(select(func.count()).select_from(LoginCode).where(LoginCode.email == email, LoginCode.created_at > now - timedelta(hours=1)))
    if recent >= settings.codes_per_hour_per_email:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "A code was already sent a few times; check your inbox or try again in an hour")
    q.append(time.monotonic())
    code = f"{secrets.randbelow(10**6):06d}"
    row = LoginCode(email=email, code_hash=_hash(email, code), expires_at=now + timedelta(minutes=settings.code_minutes))
    db.add(row)
    db.commit()
    try:
        send_code(email, code)
    except (OSError, smtplib.SMTPException):
        log.exception("could not send a sign-in code")
        db.delete(row)
        db.commit()
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The email could not be sent; try again later")
    return {"sent": True, "minutes": settings.code_minutes}


@router.post("/email/verify", response_model=Token)
def email_verify(body: EmailVerify, db: Session = Depends(get_db)) -> Token:
    """Checks the code. A new address gets a read-only viewer account; an existing one signs in as itself."""
    _need_email_login()
    email, now = body.email.lower(), datetime.now(UTC)
    wrong = HTTPException(status.HTTP_401_UNAUTHORIZED, "That code is wrong or has expired")
    row = db.scalars(select(LoginCode).where(LoginCode.email == email).order_by(LoginCode.id.desc())).first()
    if row is None or _utc(row.expires_at) <= now or row.attempts >= settings.code_attempts:
        raise wrong
    row.attempts += 1  # counted before the check, so guessing is capped at a few tries per code
    db.commit()
    if not hmac.compare_digest(row.code_hash, _hash(email, body.code)):
        audit(db, "email.code.failed", None, email)
        raise wrong
    for old in db.scalars(select(LoginCode).where(LoginCode.email == email)).all():
        db.delete(old)  # a code works once
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, password_hash=hash_password(secrets.token_urlsafe(32)), role="viewer")  # no known password
        db.add(user)
        db.commit()
        audit(db, "user.create", None, f"{email} as viewer, by email code")
    db.commit()
    audit(db, "login.ok", user.id, "email code")
    return Token(access_token=create_token(user))
