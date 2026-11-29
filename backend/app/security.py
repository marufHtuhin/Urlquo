"""Password hashing (bcrypt directly) and JWT helpers.

passlib 1.9.5 is incompatible with bcrypt >= 4.1 (it reads bcrypt.__about__,
removed in newer bcrypt), so hashing goes through the bcrypt library
directly and passlib is not a dependency.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from .config import settings

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24
UNLOCK_TOKEN_EXPIRE_MINUTES = 5


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def _encode(payload: dict, expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    to_encode = dict(payload)
    # iat as an int (unix seconds): deps.get_current_user compares it
    # against password_changed_at, which is stored truncated to whole
    # seconds for exactly this reason.
    to_encode.update({"exp": now + expires_delta, "iat": int(now.timestamp())})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)


def create_access_token(user_id: int, email: str) -> str:
    return _encode(
        {"sub": str(user_id), "email": email, "type": "access"},
        timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS),
    )


def create_unlock_token(code: str) -> str:
    return _encode(
        {"sub": code, "code": code, "type": "unlock"},
        timedelta(minutes=UNLOCK_TOKEN_EXPIRE_MINUTES),
    )


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None
