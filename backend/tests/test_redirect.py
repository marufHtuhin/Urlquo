"""Redirect, click recording, expiry, max-clicks, and password-flow tests."""
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.config import settings
from conftest import auth_headers, make_link

CHROME_WIN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
FIREFOX_LINUX = "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0"
SAFARI_MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_2) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15"
EDGE_WIN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0"
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
ANDROID = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.6099.0 Mobile Safari/537.36"
IPAD = "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"


def test_redirect_302_to_long_url(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, url="https://example.com/target-page")
    r = client.get(f"/{link['code']}", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"] == "https://example.com/target-page"


def test_redirect_increments_click_count(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    client.get(f"/{link['code']}", follow_redirects=False)
    client.get(f"/{link['code']}", follow_redirects=False)
    got = client.get(f"/api/links/{link['id']}", headers=headers).json()
    assert got["click_count"] == 2


def test_redirect_records_referrer(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    client.get(f"/{link['code']}", headers={"Referer": "https://google.com/search"}, follow_redirects=False)
    stats = client.get(f"/api/links/{link['id']}/stats", headers=headers).json()
    assert stats["total_clicks"] == 1
    assert stats["referrers"][0]["referrer"] == "https://google.com/search"
    assert stats["referrers"][0]["clicks"] == 1


def test_redirect_no_referrer_recorded_as_unknown(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    client.get(f"/{link['code']}", follow_redirects=False)
    stats = client.get(f"/api/links/{link['id']}/stats", headers=headers).json()
    assert stats["referrers"][0]["referrer"] == "Unknown"


def test_redirect_country_always_unknown(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    client.get(f"/{link['code']}", follow_redirects=False)
    stats = client.get(f"/api/links/{link['id']}/stats", headers=headers).json()
    assert stats["countries"] == [{"country": "Unknown", "clicks": 1}]


@pytest.mark.parametrize(
    "ua,device,browser,os_name",
    [
        (CHROME_WIN, "Desktop", "Chrome", "Windows"),
        (FIREFOX_LINUX, "Desktop", "Firefox", "Linux"),
        (SAFARI_MAC, "Desktop", "Safari", "macOS"),
        (EDGE_WIN, "Desktop", "Edge", "Windows"),
        (IPHONE, "Mobile", "Safari", "iOS"),
        (ANDROID, "Mobile", "Chrome", "Android"),
        (IPAD, "Tablet", "Safari", "iOS"),
        ("SomeBot/1.0", "Desktop", "Other", "Other"),
    ],
)
def test_user_agent_parsing(client, ua, device, browser, os_name):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    client.get(f"/{link['code']}", headers={"User-Agent": ua}, follow_redirects=False)
    stats = client.get(f"/api/links/{link['id']}/stats", headers=headers).json()
    assert stats["devices"] == [{"device": device, "clicks": 1}]
    assert stats["browsers"] == [{"browser": browser, "clicks": 1}]


def test_redirect_unknown_code_404(client):
    r = client.get("/definitely-not-a-code", follow_redirects=False)
    assert r.status_code == 404


def test_redirect_expired_410(client):
    headers, _ = auth_headers(client)
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    link = make_link(client, headers, expires_at=past)
    r = client.get(f"/{link['code']}", follow_redirects=False)
    assert r.status_code == 410


def test_redirect_expired_does_not_record_click(client):
    headers, _ = auth_headers(client)
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    link = make_link(client, headers, expires_at=past)
    client.get(f"/{link['code']}", follow_redirects=False)
    got = client.get(f"/api/links/{link['id']}", headers=headers).json()
    assert got["click_count"] == 0


def test_redirect_not_yet_expired_works(client):
    headers, _ = auth_headers(client)
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    link = make_link(client, headers, expires_at=future)
    r = client.get(f"/{link['code']}", follow_redirects=False)
    assert r.status_code == 302


def test_max_clicks_allows_up_to_limit(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, max_clicks=2)
    assert client.get(f"/{link['code']}", follow_redirects=False).status_code == 302
    assert client.get(f"/{link['code']}", follow_redirects=False).status_code == 302
    assert client.get(f"/{link['code']}", follow_redirects=False).status_code == 410


def test_max_clicks_1_single_use(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, max_clicks=1)
    assert client.get(f"/{link['code']}", follow_redirects=False).status_code == 302
    assert client.get(f"/{link['code']}", follow_redirects=False).status_code == 410


def test_max_clicks_limit_does_not_record_extra_click(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, max_clicks=1)
    client.get(f"/{link['code']}", follow_redirects=False)
    client.get(f"/{link['code']}", follow_redirects=False)
    got = client.get(f"/api/links/{link['id']}", headers=headers).json()
    assert got["click_count"] == 1


def test_password_link_401_without_token(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, alias="locked-link", password="hunter2")
    r = client.get("/locked-link", follow_redirects=False)
    assert r.status_code == 401
    assert r.json()["detail"]["password_required"] is True
    assert r.json()["detail"]["code"] == "locked-link"


def test_password_link_no_click_recorded_without_token(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, alias="locked-link", password="hunter2")
    client.get("/locked-link", follow_redirects=False)
    got = client.get(f"/api/links/{link['id']}", headers=headers).json()
    assert got["click_count"] == 0


def test_unlock_wrong_password_401(client):
    headers, _ = auth_headers(client)
    make_link(client, headers, alias="locked-link", password="hunter2")
    r = client.post("/api/public/links/locked-link/unlock", json={"password": "wrongpass"})
    assert r.status_code == 401


def test_unlock_unknown_code_404(client):
    r = client.post("/api/public/links/no-such-code/unlock", json={"password": "whatever"})
    assert r.status_code == 404


def test_unlock_no_password_set_400(client):
    headers, _ = auth_headers(client)
    make_link(client, headers, alias="open-link")
    r = client.post("/api/public/links/open-link/unlock", json={"password": "whatever"})
    assert r.status_code == 400


def test_unlock_then_redirect_works(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, alias="locked-link", password="hunter2", url="https://example.com/secret")
    r = client.post("/api/public/links/locked-link/unlock", json={"password": "hunter2"})
    assert r.status_code == 200
    token = r.json()["token"]
    assert token
    r = client.get(f"/locked-link?token={token}", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"] == "https://example.com/secret"
    got = client.get(f"/api/links/{link['id']}", headers=headers).json()
    assert got["click_count"] == 1


def test_unlock_token_for_other_code_401(client):
    headers, _ = auth_headers(client)
    make_link(client, headers, alias="link-one", password="hunter2")
    make_link(client, headers, alias="link-two", password="hunter2")
    token = client.post("/api/public/links/link-one/unlock", json={"password": "hunter2"}).json()["token"]
    r = client.get(f"/link-two?token={token}", follow_redirects=False)
    assert r.status_code == 401


def test_unlock_token_expired_401(client):
    headers, _ = auth_headers(client)
    make_link(client, headers, alias="locked-link", password="hunter2")
    past = datetime.now(timezone.utc) - timedelta(minutes=10)
    token = jwt.encode(
        {"sub": "locked-link", "code": "locked-link", "type": "unlock", "exp": past},
        settings.SECRET_KEY,
        algorithm="HS256",
    )
    r = client.get(f"/locked-link?token={token}", follow_redirects=False)
    assert r.status_code == 401


def test_access_token_cannot_unlock_redirect(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, alias="locked-link", password="hunter2")
    access = headers["Authorization"].split(" ", 1)[1]
    r = client.get(f"/locked-link?token={access}", follow_redirects=False)
    assert r.status_code == 401
