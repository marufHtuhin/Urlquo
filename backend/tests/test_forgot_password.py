"""Forgot/reset password (v2): email OTP flow via Brevo.

The Brevo send is ALWAYS mocked in these tests (``mocked_send`` fixture)
— no test ever touches the real Brevo API. The plain OTP is captured
from the mocked call's arguments, exactly as a user would read it from
their inbox. One test deliberately runs WITHOUT the mock to prove the
endpoint does not crash when Brevo is unconfigured (the service returns
False before any network call in that case).
"""
from __future__ import annotations

import hashlib
from datetime import timedelta
from unittest.mock import Mock

import pytest

from app.models import PasswordResetToken, User
from app.rate_limit import limiter
from conftest import auth_headers, register, wait_for_next_second

PASSWORD = "secret123"
NEW_PASSWORD = "newsecret456"
FORGOT_GENERIC = "If an account exists for this email, a reset code has been sent."
RESET_INVALID = "Invalid or expired reset code."
RESET_SUCCESS = "Password reset successfully. You can now sign in with your new password."

# Mock path: auth.py does ``from ..services import email_service`` and calls
# ``email_service.send_password_reset_otp(...)``.
_SEND_PATH = "app.routers.auth.email_service.send_password_reset_otp"


@pytest.fixture()
def mocked_send(monkeypatch):
    """Mock the Brevo send; return the Mock so tests can read the OTP
    from its call arguments: ``mock.call_args[0] == (email, otp)``."""
    mock = Mock(return_value=True)
    monkeypatch.setattr(_SEND_PATH, mock)
    return mock


def _tokens_for(db, user_id: int) -> list[PasswordResetToken]:
    """All reset-token rows for a user, oldest first."""
    db.expire_all()
    return (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.user_id == user_id)
        .order_by(PasswordResetToken.id.asc())
        .all()
    )


def _forgot(client, email: str):
    return client.post("/api/auth/forgot-password", json={"email": email})


def _reset(client, email: str, otp: str, new_password: str = NEW_PASSWORD):
    return client.post(
        "/api/auth/reset-password",
        json={"email": email, "otp": otp, "new_password": new_password},
    )


def _wrong_otp(real_otp: str) -> str:
    """A 6-digit code guaranteed to differ from the real one."""
    return "000000" if real_otp != "000000" else "111111"


# --- forgot-password ---------------------------------------------------------

def test_forgot_password_existing_user_sends_code_and_stores_hash(client, db, mocked_send):
    data = register(client, "reset@example.com", PASSWORD)

    response = _forgot(client, "reset@example.com")

    assert response.status_code == 200
    assert response.json()["message"] == FORGOT_GENERIC
    # Exactly one send, to the right address, with a 6-digit code.
    mocked_send.assert_called_once()
    sent_email, otp = mocked_send.call_args[0]
    assert sent_email == "reset@example.com"
    assert len(otp) == 6 and otp.isdigit()

    # One token row; the OTP itself is NEVER stored — only its sha256 hex.
    tokens = _tokens_for(db, data["user"]["id"])
    assert len(tokens) == 1
    token = tokens[0]
    assert token.token_hash == hashlib.sha256(otp.encode()).hexdigest()
    assert len(token.token_hash) == 64
    assert otp not in token.token_hash
    assert token.used is False
    assert token.attempts == 0
    # 10-minute expiry: in the future, and not absurdly far out.
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    assert now < token.expires_at <= now + timedelta(minutes=11)


def test_forgot_password_unknown_email_returns_generic_without_sending(client, db, mocked_send):
    # No user exists for this address at all.
    response = _forgot(client, "nobody@example.com")

    # The SAME generic 200 as for a real user: no enumeration leak.
    assert response.status_code == 200
    assert response.json()["message"] == FORGOT_GENERIC
    mocked_send.assert_not_called()
    assert db.query(PasswordResetToken).count() == 0


def test_forgot_password_unconfigured_email_still_returns_200(client, db):
    """Brevo not configured (the default in tests): the endpoint must
    still return the generic 200 and still create the token row — the
    service returns False without raising, and the code path must not
    crash."""
    register(client, "reset@example.com", PASSWORD)
    response = _forgot(client, "reset@example.com")
    assert response.status_code == 200
    assert response.json()["message"] == FORGOT_GENERIC
    user = db.query(User).filter(User.email == "reset@example.com").first()
    assert len(_tokens_for(db, user.id)) == 1


def test_forgot_password_second_request_invalidates_first(client, db, mocked_send):
    data = register(client, "reset@example.com", PASSWORD)
    _forgot(client, "reset@example.com")
    first_otp = mocked_send.call_args[0][1]

    response = _forgot(client, "reset@example.com")

    assert response.status_code == 200
    assert mocked_send.call_count == 2
    tokens = _tokens_for(db, data["user"]["id"])
    assert len(tokens) == 2
    assert tokens[0].used is True  # superseded
    assert tokens[1].used is False
    # The old code no longer works.
    assert _reset(client, "reset@example.com", first_otp).status_code == 400


def test_forgot_password_hourly_cap_sends_nothing(client, db, mocked_send):
    """At most 3 codes per email per hour; the 4th request returns the
    generic 200 but creates no token and sends nothing."""
    register(client, "reset@example.com", PASSWORD)
    for _ in range(3):
        assert _forgot(client, "reset@example.com").status_code == 200
    assert mocked_send.call_count == 3

    response = _forgot(client, "reset@example.com")

    assert response.status_code == 200
    assert response.json()["message"] == FORGOT_GENERIC
    assert mocked_send.call_count == 3
    user = db.query(User).filter(User.email == "reset@example.com").first()
    assert len(_tokens_for(db, user.id)) == 3


# --- reset-password ----------------------------------------------------------

def test_reset_password_success(client, db, mocked_send):
    headers, data = auth_headers(client, "reset@example.com", PASSWORD)
    old_token = data["access_token"]
    _forgot(client, "reset@example.com")
    otp = mocked_send.call_args[0][1]

    wait_for_next_second()
    response = _reset(client, "reset@example.com", otp)

    assert response.status_code == 200
    assert response.json()["message"] == RESET_SUCCESS
    # The old session is killed by the reset...
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    # ...and the new password works.
    login = client.post(
        "/api/auth/login",
        json={"email": "reset@example.com", "password": NEW_PASSWORD},
    )
    assert login.status_code == 200
    # The token row is consumed.
    tokens = _tokens_for(db, data["user"]["id"])
    assert len(tokens) == 1 and tokens[0].used is True


def test_reset_password_wrong_otp_400_and_increments_attempts(client, db, mocked_send):
    register(client, "reset@example.com", PASSWORD)
    _forgot(client, "reset@example.com")
    otp = mocked_send.call_args[0][1]

    response = _reset(client, "reset@example.com", _wrong_otp(otp))

    assert response.status_code == 400
    assert response.json()["detail"] == RESET_INVALID
    user = db.query(User).filter(User.email == "reset@example.com").first()
    token = _tokens_for(db, user.id)[0]
    assert token.attempts == 1
    assert token.used is False
    # The real code still works after one wrong guess.
    assert _reset(client, "reset@example.com", otp).status_code == 200


def test_reset_password_locks_after_five_wrong_attempts(client, db, mocked_send):
    register(client, "reset@example.com", PASSWORD)
    _forgot(client, "reset@example.com")
    otp = mocked_send.call_args[0][1]
    wrong = _wrong_otp(otp)

    for i in range(5):
        assert _reset(client, "reset@example.com", wrong).status_code == 400
    user = db.query(User).filter(User.email == "reset@example.com").first()
    token = _tokens_for(db, user.id)[0]
    assert token.attempts == 5
    assert token.used is True  # locked
    # Even the correct code is now rejected.
    assert _reset(client, "reset@example.com", otp).status_code == 400


def test_reset_password_expired_otp_rejected(client, db, mocked_send):
    data = register(client, "reset@example.com", PASSWORD)
    _forgot(client, "reset@example.com")
    otp = mocked_send.call_args[0][1]
    token = _tokens_for(db, data["user"]["id"])[0]
    token.expires_at = token.expires_at - timedelta(minutes=11)
    db.commit()

    response = _reset(client, "reset@example.com", otp)

    assert response.status_code == 400
    assert response.json()["detail"] == RESET_INVALID


def test_reset_password_unknown_email_400(client, mocked_send):
    response = _reset(client, "nobody@example.com", "123456")
    assert response.status_code == 400
    assert response.json()["detail"] == RESET_INVALID


def test_reset_password_no_token_400(client):
    register(client, "reset@example.com", PASSWORD)
    response = _reset(client, "reset@example.com", "123456")
    assert response.status_code == 400
    assert response.json()["detail"] == RESET_INVALID


# --- change-password ---------------------------------------------------------

def test_change_password_wrong_current_401(client):
    headers, _ = auth_headers(client, "change@example.com", PASSWORD)
    response = client.post(
        "/api/auth/change-password",
        json={"current_password": "wrongpass", "new_password": NEW_PASSWORD},
        headers=headers,
    )
    assert response.status_code == 401


def test_change_password_success_returns_fresh_token_and_kills_old(client):
    headers, data = auth_headers(client, "change@example.com", PASSWORD)
    old_token = data["access_token"]

    wait_for_next_second()
    response = client.post(
        "/api/auth/change-password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["access_token"] != old_token
    assert body["user"]["email"] == "change@example.com"
    # The fresh token works...
    fresh = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.get("/api/auth/me", headers=fresh).status_code == 200
    # ...the old one does not.
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    # And the new password logs in.
    login = client.post(
        "/api/auth/login",
        json={"email": "change@example.com", "password": NEW_PASSWORD},
    )
    assert login.status_code == 200


def test_token_issued_before_password_change_rejected(client, db):
    """Direct check of the iat rule: a token minted before
    password_changed_at is rejected even without going through the
    change endpoint."""
    headers, data = auth_headers(client, "change@example.com", PASSWORD)
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    user = db.query(User).filter(User.email == "change@example.com").first()
    from datetime import datetime, timezone

    user.password_changed_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=60)
    db.commit()

    assert client.get("/api/auth/me", headers=headers).status_code == 401


# --- rate limiting -----------------------------------------------------------

def test_login_rate_limit_returns_429_after_five_attempts(client):
    """The limiter is disabled under TESTING by default; this test flips
    it on, proves the 6th login in a minute is a JSON 429, and flips it
    back off — the rest of the suite must never be rate-limited."""
    register(client, "limited@example.com", PASSWORD)
    # A unique X-Forwarded-For IP: the key function prefers XFF, so this
    # test's bucket cannot collide with any other test's.
    headers = {"X-Forwarded-For": "203.0.113.99"}
    assert limiter.enabled is False  # disabled under TESTING

    limiter.enabled = True
    try:
        for _ in range(5):
            response = client.post(
                "/api/auth/login",
                json={"email": "limited@example.com", "password": PASSWORD},
                headers=headers,
            )
            assert response.status_code == 200
        sixth = client.post(
            "/api/auth/login",
            json={"email": "limited@example.com", "password": PASSWORD},
            headers=headers,
        )
        assert sixth.status_code == 429
        assert "detail" in sixth.json()
    finally:
        limiter.enabled = False

    assert limiter.enabled is False
    # And logins work again immediately once the limiter is off.
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "limited@example.com", "password": PASSWORD},
        ).status_code
        == 200
    )


def test_me_includes_is_admin(client, db):
    from conftest import admin_headers

    headers, _ = admin_headers(client, db, "admin2@example.com")
    r = client.get("/api/auth/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["is_admin"] is True
