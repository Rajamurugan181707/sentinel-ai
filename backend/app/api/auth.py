import re
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas import Credentials, NewUser, Token, UserOut
from app.api.schemas import EMAIL
from app.api.security import DUMMY_HASH, create_token, current_user, hash_password, require_role, verify_password
from app.config import settings
from app.database.audit import audit
from app.database.models import User
from app.database.session import get_db

router = APIRouter(prefix="/auth", tags=["auth"])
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
