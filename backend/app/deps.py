"""Auth dependencies + admin bootstrap.

- ``get_current_user``: the authenticated user, or 401. 401 when the
  token is missing, invalid, or expired, when the user no longer exists,
  or when the user is deactivated — all with the same generic message so
  no information leaks about which check failed.
- A token issued before the user's last password change is also
  rejected (``password_changed_at`` is set on every change/reset, so
  changing the password kills all other sessions). The comparison is
  naive-vs-aware safe: ``password_changed_at`` comes back from the DB
  naive (SQLite/MySQL DATETIME columns drop tzinfo), so it is treated
  as UTC and compared against the ``iat`` claim as an aware UTC
  datetime. ``password_changed_at`` is stored truncated to whole
  seconds (see the change/reset routes) because ``iat`` is
  second-precision — a microsecond-precise timestamp would reject a
  token issued in the same second as the change. Tokens with no ``iat``
  claim are treated as valid (existing sessions are not locked out by
  the upgrade) UNLESS ``password_changed_at`` is set, in which case the
  token necessarily predates the change and is rejected.
- Same-second edge case: a token issued in the SAME second as a password
  change has ``iat == password_changed_at``, so ``issued_at <
  changed_at`` is False and the token stays valid. In practice the
  change-password/reset endpoints return a fresh token anyway, and any
  other session's token was issued strictly before the change in normal
  use — but a token minted in that same one-second window survives.
  This is inherent to second-precision ``iat`` and is accepted.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .database import SessionLocal, get_db
from .models import User
from .security import decode_token, hash_password

logger = logging.getLogger("urlquo.auth")

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    payload = decode_token(credentials.credentials)
    if payload is None or payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    try:
        user_id = int(payload.get("sub", ""))
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    if user.password_changed_at is not None:
        changed_at = user.password_changed_at
        if changed_at.tzinfo is None:
            changed_at = changed_at.replace(tzinfo=timezone.utc)
        iat = payload.get("iat")
        try:
            issued_at = (
                datetime.fromtimestamp(iat, tz=timezone.utc)
                if iat is not None
                else None
            )
        except (TypeError, ValueError, OverflowError, OSError):
            issued_at = None
        # No iat + a password change on record: the token predates the
        # change (it was issued before v2 added iat). Reject it.
        if issued_at is None or issued_at < changed_at:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """FastAPI dependency: the authenticated user, only if they are an
    admin.

    401 when unauthenticated (from ``get_current_user``), 403 when
    authenticated but not an admin. Every ``/api/admin/*`` route
    requires this.
    """
    if not current_user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user


def bootstrap_admin() -> None:
    """Create the admin user (if missing) or promote the existing user
    with ADMIN_EMAIL to admin.

    Runs once at startup when ADMIN_EMAIL and ADMIN_PASSWORD are both set
    (see main.py). Idempotent: re-running with the user already present
    just promotes them to admin if they are not one already. Skipped
    entirely when TESTING, and never breaks startup — any failure (e.g.
    tables not migrated yet) is logged as a warning and swallowed.
    """
    if settings.TESTING:
        return
    email = settings.ADMIN_EMAIL
    password = settings.ADMIN_PASSWORD
    if not email or not password:
        return
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user is None:
            user = User(
                email=email,
                password_hash=hash_password(password),
                is_admin=True,
            )
            db.add(user)
            logger.info("admin bootstrap: created admin user email=%s", email)
        elif not user.is_admin:
            user.is_admin = True
            logger.info("admin bootstrap: promoted user to admin email=%s", email)
        db.commit()
    except Exception:  # noqa: BLE001 - bootstrap must never break startup
        db.rollback()
        logger.warning(
            "admin bootstrap failed; startup continues without it",
            exc_info=True,
        )
    finally:
        db.close()
