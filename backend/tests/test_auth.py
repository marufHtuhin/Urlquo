"""Auth tests: register / login / me."""
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.config import settings
from conftest import auth_headers, register


def test_register_success(client):
    r = client.post("/api/auth/register", json={"email": "a@example.com", "password": "secret123"})
    assert r.status_code == 201
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "a@example.com"
    assert isinstance(body["user"]["id"], int)


def test_register_returns_no_password(client):
    r = client.post("/api/auth/register", json={"email": "a@example.com", "password": "secret123"})
    assert "password" not in r.text
    assert "password_hash" not in r.text


def test_register_duplicate_email_400(client):
    register(client, "dup@example.com")
    r = client.post("/api/auth/register", json={"email": "dup@example.com", "password": "otherpass"})
    assert r.status_code == 400


def test_register_duplicate_email_same_case_only(client):
    register(client, "dup@example.com")
    r = client.post("/api/auth/register", json={"email": "DUP@example.com", "password": "otherpass"})
    # Email uniqueness is case-sensitive in this implementation; must not 500.
    assert r.status_code in (201, 400)


@pytest.mark.parametrize("email", ["not-an-email", "missing@", "@missing.com", "a b@c.com", ""])
def test_register_invalid_email_rejected(client, email):
    r = client.post("/api/auth/register", json={"email": email, "password": "secret123"})
    assert r.status_code == 422


@pytest.mark.parametrize("payload", [{}, {"email": "a@example.com"}, {"password": "secret123"}])
def test_register_missing_fields_422(client, payload):
    r = client.post("/api/auth/register", json=payload)
    assert r.status_code == 422


def test_login_success(client):
    register(client, "login@example.com", "mypassword")
    r = client.post("/api/auth/login", json={"email": "login@example.com", "password": "mypassword"})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "login@example.com"


def test_login_wrong_password_401(client):
    register(client, "login@example.com", "mypassword")
    r = client.post("/api/auth/login", json={"email": "login@example.com", "password": "wrongpass"})
    assert r.status_code == 401


def test_login_unknown_email_401(client):
    r = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "whatever"})
    assert r.status_code == 401


def test_login_wrong_password_no_token_leaked(client):
    register(client, "login@example.com", "mypassword")
    r = client.post("/api/auth/login", json={"email": "login@example.com", "password": "wrongpass"})
    assert "access_token" not in r.json()


def test_me_returns_current_user(client):
    headers, data = auth_headers(client, "me@example.com")
    r = client.get("/api/auth/me", headers=headers)
    assert r.status_code == 200
    assert r.json() == {"id": data["user"]["id"], "email": "me@example.com", "is_admin": False}


def test_me_no_token_401(client):
    r = client.get("/api/auth/me")
    assert r.status_code == 401


def test_me_garbage_token_401(client):
    r = client.get("/api/auth/me", headers={"Authorization": "Bearer garbage.token.here"})
    assert r.status_code == 401


def test_me_missing_bearer_scheme_401(client):
    headers, data = auth_headers(client)
    r = client.get("/api/auth/me", headers={"Authorization": data["access_token"]})
    assert r.status_code == 401


def test_me_expired_token_401(client):
    headers, data = auth_headers(client)
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    token = jwt.encode(
        {"sub": str(data["user"]["id"]), "email": data["user"]["email"], "type": "access", "exp": past},
        settings.SECRET_KEY,
        algorithm="HS256",
    )
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_me_unlock_token_rejected(client):
    # An unlock token must not authenticate as a user.
    from app.security import create_unlock_token

    token = create_unlock_token("abc123")
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_two_users_get_distinct_tokens(client):
    _, d1 = auth_headers(client, "one@example.com")
    _, d2 = auth_headers(client, "two@example.com")
    assert d1["user"]["id"] != d2["user"]["id"]
    assert d1["access_token"] != d2["access_token"]


def test_login_token_works_for_me(client):
    register(client, "tok@example.com", "pw123456")
    login = client.post("/api/auth/login", json={"email": "tok@example.com", "password": "pw123456"})
    token = login.json()["access_token"]
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
