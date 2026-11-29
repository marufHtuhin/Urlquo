"""Pytest fixtures: fresh SQLite DB per test, TestClient with get_db overridden.

Environment is configured BEFORE any ``app.*`` module is imported:
``TESTING=1`` so the rate limiter is disabled and the admin bootstrap is
skipped under pytest.
"""
import os
import sys
import tempfile
import time
from datetime import datetime, timezone

# --- environment setup (must precede any `app.*` import) -------------------
os.environ["TESTING"] = "1"

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, User  # noqa: E402


@pytest.fixture()
def db_path(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture()
def client(db_path):
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    from fastapi.testclient import TestClient

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture()
def db(client, db_path):
    """A raw SQLAlchemy session on the same test DB, for seeding and
    asserting on stored rows. (``client`` must come first so the tables
    exist.)"""
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def wait_for_next_second() -> None:
    """Sleep until the next whole UTC second (at most ~1.05s).

    JWT ``iat`` and ``password_changed_at`` are both second-precision,
    and a token issued in the SAME second as a password change is NOT
    invalidated (``issued_at < changed_at`` is False when equal). Tests
    asserting that a password change/reset kills an old token must call
    this after the token was issued, or they flake whenever both land
    in the same second.
    """
    now = datetime.now(timezone.utc)
    sleep = 1.0 - (now.microsecond / 1_000_000) + 0.05
    time.sleep(sleep)


def make_admin(client, db, email="admin@example.com", password="adminpass123"):
    """Register a user via the API, then flip is_admin in the DB.

    The registration token stays valid: get_current_user loads the user
    (and is_admin) fresh from the DB on every request, so a flag set
    after the token was issued is honoured immediately.
    """
    data = register(client, email=email, password=password)
    row = db.query(User).filter(User.email == email).first()
    assert row is not None
    row.is_admin = True
    db.commit()
    return data


def admin_headers(client, db, email="admin@example.com", password="adminpass123"):
    data = make_admin(client, db, email=email, password=password)
    return {"Authorization": f"Bearer {data['access_token']}"}, data


def register(client, email="user@example.com", password="secret123"):
    r = client.post("/api/auth/register", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    return r.json()


def auth_headers(client, email="user@example.com", password="secret123"):
    data = register(client, email=email, password=password)
    return {"Authorization": f"Bearer {data['access_token']}"}, data


def make_link(client, headers, **overrides):
    payload = {"url": "https://example.com/landing"}
    payload.update(overrides)
    r = client.post("/api/links", json=payload, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()
