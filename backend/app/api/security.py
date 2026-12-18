from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database.models import User
from app.database.session import get_db

_hasher = PasswordHasher()
_oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
ROLES = ("admin", "analyst", "viewer")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


DUMMY_HASH = _hasher.hash("not-a-real-password")  # checked when the email is unknown, so timing does not reveal accounts


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_token(user: User) -> str:
    exp = datetime.now(UTC) + timedelta(minutes=settings.token_minutes)
    return jwt.encode({"sub": str(user.id), "exp": exp}, settings.secret_key, algorithm="HS256")


def current_user(token: str = Depends(_oauth2), db: Session = Depends(get_db)) -> User:
    unauthorised = HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token", {"WWW-Authenticate": "Bearer"})
    try:
        sub = jwt.decode(token, settings.secret_key, algorithms=["HS256"])["sub"]
    except (jwt.PyJWTError, KeyError):
        raise unauthorised
    user = db.get(User, int(sub))
    if user is None:
        raise unauthorised
    return user


def require_role(*allowed: str):
    def check(user: User = Depends(current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role cannot do this")
        return user

    return check
