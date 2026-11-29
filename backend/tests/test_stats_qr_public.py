"""Stats, QR, and public seller-info tests."""
from datetime import date, timedelta

import pytest

from conftest import auth_headers, make_link


def _click(client, code, referer=None, ua=None):
    headers = {}
    if referer:
        headers["Referer"] = referer
    if ua:
        headers["User-Agent"] = ua
    return client.get(f"/{code}", headers=headers, follow_redirects=False)


def test_stats_empty_link(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    r = client.get(f"/api/links/{link['id']}/stats", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total_clicks"] == 0
    assert len(body["by_day"]) == 30
    assert all(d["clicks"] == 0 for d in body["by_day"])
    assert body["referrers"] == []
    assert body["devices"] == []
    assert body["browsers"] == []
    assert body["countries"] == []


def test_stats_by_day_zero_filled_and_ordered(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    r = client.get(f"/api/links/{link['id']}/stats", headers=headers)
    dates = [d["date"] for d in r.json()["by_day"]]
    today = date.today()
    expected = [(today - timedelta(days=i)).isoformat() for i in range(29, -1, -1)]
    assert dates == expected
    assert dates[-1] == today.isoformat()


def test_stats_counts_clicks_by_day(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    _click(client, link["code"])
    _click(client, link["code"])
    _click(client, link["code"])
    body = client.get(f"/api/links/{link['id']}/stats", headers=headers).json()
    assert body["total_clicks"] == 3
    assert body["by_day"][-1]["clicks"] == 3
    assert sum(d["clicks"] for d in body["by_day"]) == 3


def test_stats_referrers_top_10(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    for i in range(12):
        _click(client, link["code"], referer=f"https://site{i}.com")
    _click(client, link["code"], referer="https://site0.com")
    body = client.get(f"/api/links/{link['id']}/stats", headers=headers).json()
    assert body["total_clicks"] == 13
    assert len(body["referrers"]) == 10
    assert body["referrers"][0]["referrer"] == "https://site0.com"
    assert body["referrers"][0]["clicks"] == 2


def test_stats_referrers_sorted_desc(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    for _ in range(3):
        _click(client, link["code"], referer="https://a.com")
    _click(client, link["code"], referer="https://b.com")
    body = client.get(f"/api/links/{link['id']}/stats", headers=headers).json()
    assert [r["referrer"] for r in body["referrers"]] == ["https://a.com", "https://b.com"]
    assert [r["clicks"] for r in body["referrers"]] == [3, 1]


def test_stats_devices_and_browsers(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    chrome_win = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
    iphone = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1"
    _click(client, link["code"], ua=chrome_win)
    _click(client, link["code"], ua=chrome_win)
    _click(client, link["code"], ua=iphone)
    body = client.get(f"/api/links/{link['id']}/stats", headers=headers).json()
    assert {d["device"]: d["clicks"] for d in body["devices"]} == {"Desktop": 2, "Mobile": 1}
    assert {b["browser"]: b["clicks"] for b in body["browsers"]} == {"Chrome": 2, "Safari": 1}
    assert body["countries"] == [{"country": "Unknown", "clicks": 3}]


def test_stats_other_user_404(client):
    h1, _ = auth_headers(client, "u1@example.com")
    h2, _ = auth_headers(client, "u2@example.com")
    link = make_link(client, h1)
    r = client.get(f"/api/links/{link['id']}/stats", headers=h2)
    assert r.status_code == 404


def test_stats_nonexistent_404(client):
    headers, _ = auth_headers(client)
    assert client.get("/api/links/999999/stats", headers=headers).status_code == 404


def test_stats_requires_auth(client):
    assert client.get("/api/links/1/stats").status_code == 401


def test_qr_returns_png(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    r = client.get(f"/api/links/{link['id']}/qr", headers=headers)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/png")
    assert r.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(r.content) > 100


def test_qr_different_codes_differ(client):
    headers, _ = auth_headers(client)
    a = make_link(client, headers)
    b = make_link(client, headers)
    ra = client.get(f"/api/links/{a['id']}/qr", headers=headers).content
    rb = client.get(f"/api/links/{b['id']}/qr", headers=headers).content
    assert ra != rb


def test_qr_other_user_404(client):
    h1, _ = auth_headers(client, "u1@example.com")
    h2, _ = auth_headers(client, "u2@example.com")
    link = make_link(client, h1)
    assert client.get(f"/api/links/{link['id']}/qr", headers=h2).status_code == 404


def test_qr_nonexistent_404(client):
    headers, _ = auth_headers(client)
    assert client.get("/api/links/999999/qr", headers=headers).status_code == 404


def test_qr_requires_auth(client):
    assert client.get("/api/links/1/qr").status_code == 401


def test_public_info_with_seller(client):
    headers, _ = auth_headers(client)
    make_link(
        client,
        headers,
        alias="seller-page",
        seller={"title": "Used Bike", "price_bdt": 45000, "bkash_number": "01711111111", "whatsapp_number": "01822222222", "description": "Barely used"},
    )
    r = client.get("/api/public/links/seller-page")
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == "seller-page"
    assert body["url"] == "https://example.com/landing"
    assert body["password_required"] is False
    assert body["expired"] is False
    assert body["seller"]["title"] == "Used Bike"
    assert float(body["seller"]["price_bdt"]) == 45000
    assert body["seller"]["bkash_number"] == "01711111111"


def test_public_info_no_seller_null(client):
    headers, _ = auth_headers(client)
    make_link(client, headers, alias="plain-link")
    r = client.get("/api/public/links/plain-link")
    assert r.status_code == 200
    assert r.json()["seller"] is None


def test_public_info_password_required(client):
    headers, _ = auth_headers(client)
    make_link(client, headers, alias="locked-page", password="hunter2")
    r = client.get("/api/public/links/locked-page")
    assert r.status_code == 200
    assert r.json()["password_required"] is True
    assert "password_hash" not in r.text


def test_public_info_expired_flag(client):
    from datetime import datetime, timedelta, timezone

    headers, _ = auth_headers(client)
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    make_link(client, headers, alias="old-link", expires_at=past)
    r = client.get("/api/public/links/old-link")
    assert r.status_code == 200
    assert r.json()["expired"] is True


def test_public_info_unknown_404(client):
    r = client.get("/api/public/links/no-such-code")
    assert r.status_code == 404


def test_public_info_needs_no_auth(client):
    headers, _ = auth_headers(client)
    make_link(client, headers, alias="open-page")
    r = client.get("/api/public/links/open-page")
    assert r.status_code == 200
