"""Link CRUD tests."""
import re

import pytest

from conftest import auth_headers, make_link, register

INVALID_ALIASES = [
    "ab",  # too short
    "a" * 31,  # too long
    "a b",  # space
    "a/b",  # slash
    "a@b",  # @
    "a.b",  # dot
    "a#b",
    "a?b",
    "",  # empty
    "éabc",  # non-ascii
    "a\\b",
]

INVALID_URLS = [
    "ftp://example.com/file",
    "example.com",
    "http://",
    "https://",
    "",
    "javascript:alert(1)",
    "://missing-scheme.com",
    "mailto:user@example.com",
]

VALID_URLS = [
    "https://example.com",
    "http://example.com/path?q=1",
    "https://sub.example.com:8080/a/b?x=1&y=2#frag",
]


def test_create_auto_code(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    assert len(link["code"]) == 6
    assert re.fullmatch(r"[a-zA-Z0-9]{6}", link["code"])
    assert link["url"] == "https://example.com/landing"
    assert link["click_count"] == 0
    assert link["short_url"].endswith("/" + link["code"])
    assert link["short_url"].startswith("http://localhost:8000/")
    assert link["password_required"] is False
    assert "password_hash" not in link


def test_create_two_auto_codes_differ(client):
    headers, _ = auth_headers(client)
    a = make_link(client, headers)
    b = make_link(client, headers)
    assert a["code"] != b["code"]


def test_create_with_alias(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, alias="my-alias_1")
    assert link["code"] == "my-alias_1"
    assert link["short_url"] == "http://localhost:8000/my-alias_1"


def test_create_alias_conflict_409(client):
    headers, _ = auth_headers(client)
    make_link(client, headers, alias="taken-alias")
    r = client.post("/api/links", json={"url": "https://example.com/other", "alias": "taken-alias"}, headers=headers)
    assert r.status_code == 409


def test_create_alias_conflict_across_users_409(client):
    h1, _ = auth_headers(client, "u1@example.com")
    h2, _ = auth_headers(client, "u2@example.com")
    make_link(client, h1, alias="shared-alias")
    r = client.post("/api/links", json={"url": "https://example.com/other", "alias": "shared-alias"}, headers=h2)
    assert r.status_code == 409


@pytest.mark.parametrize("alias", INVALID_ALIASES)
def test_create_invalid_alias_400(client, alias):
    headers, _ = auth_headers(client)
    r = client.post("/api/links", json={"url": "https://example.com", "alias": alias}, headers=headers)
    assert r.status_code == 400, alias


@pytest.mark.parametrize("url", INVALID_URLS)
def test_create_invalid_url_400(client, url):
    headers, _ = auth_headers(client)
    r = client.post("/api/links", json={"url": url}, headers=headers)
    assert r.status_code == 400, url


@pytest.mark.parametrize("url", VALID_URLS)
def test_create_valid_urls_201(client, url):
    headers, _ = auth_headers(client)
    r = client.post("/api/links", json={"url": url}, headers=headers)
    assert r.status_code == 201, url
    assert r.json()["url"] == url


def test_create_missing_url_422(client):
    headers, _ = auth_headers(client)
    r = client.post("/api/links", json={}, headers=headers)
    assert r.status_code == 422


@pytest.mark.parametrize("max_clicks", [0, -1, -100])
def test_create_max_clicks_below_1_400(client, max_clicks):
    headers, _ = auth_headers(client)
    r = client.post("/api/links", json={"url": "https://example.com", "max_clicks": max_clicks}, headers=headers)
    assert r.status_code == 400


@pytest.mark.parametrize("max_clicks", [1, 5, 1000000])
def test_create_max_clicks_ok(client, max_clicks):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, max_clicks=max_clicks)
    assert link["max_clicks"] == max_clicks


@pytest.mark.parametrize("pw", ["a", "ab", "abc"])
def test_create_short_password_400(client, pw):
    headers, _ = auth_headers(client)
    r = client.post("/api/links", json={"url": "https://example.com", "password": pw}, headers=headers)
    assert r.status_code == 400


def test_create_with_password_sets_flag(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, password="secretpw")
    assert link["password_required"] is True
    assert "password_hash" not in link
    assert "secretpw" not in str(link)


def test_create_with_seller_fields(client):
    headers, _ = auth_headers(client)
    link = make_link(
        client,
        headers,
        seller={
            "title": "Used Laptop",
            "price_bdt": 25000,
            "bkash_number": "01700000000",
            "whatsapp_number": "01700000000",
            "description": "Good condition",
        },
    )
    assert link["seller_title"] == "Used Laptop"
    assert float(link["seller_price_bdt"]) == 25000
    assert link["seller_bkash"] == "01700000000"
    assert link["seller_whatsapp"] == "01700000000"
    assert link["seller_description"] == "Good condition"
    assert link["seller"]["title"] == "Used Laptop"


def test_create_with_expiry(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, expires_at="2099-01-01T00:00:00Z")
    assert link["expires_at"] is not None
    assert "2099-01-01" in link["expires_at"]


def test_list_newest_first(client):
    headers, _ = auth_headers(client)
    a = make_link(client, headers, alias="first-link")
    b = make_link(client, headers, alias="second-link")
    c = make_link(client, headers, alias="third-link")
    r = client.get("/api/links", headers=headers)
    assert r.status_code == 200
    codes = [l["code"] for l in r.json()]
    assert codes == ["third-link", "second-link", "first-link"]


def test_list_only_own_links(client):
    h1, _ = auth_headers(client, "u1@example.com")
    h2, _ = auth_headers(client, "u2@example.com")
    make_link(client, h1, alias="u1-link")
    make_link(client, h2, alias="u2-link")
    codes = [l["code"] for l in client.get("/api/links", headers=h1).json()]
    assert codes == ["u1-link"]
    codes = [l["code"] for l in client.get("/api/links", headers=h2).json()]
    assert codes == ["u2-link"]


def test_list_pagination(client):
    headers, _ = auth_headers(client)
    for i in range(5):
        make_link(client, headers, alias=f"page-{i}")
    page1 = client.get("/api/links?skip=0&limit=2", headers=headers).json()
    page2 = client.get("/api/links?skip=2&limit=2", headers=headers).json()
    page3 = client.get("/api/links?skip=4&limit=2", headers=headers).json()
    assert len(page1) == 2
    assert len(page2) == 2
    assert len(page3) == 1
    assert {l["code"] for l in page1} | {l["code"] for l in page2} | {l["code"] for l in page3} == {
        f"page-{i}" for i in range(5)
    }


def test_list_empty(client):
    headers, _ = auth_headers(client)
    assert client.get("/api/links", headers=headers).json() == []


def test_list_limit_capped(client):
    headers, _ = auth_headers(client)
    make_link(client, headers)
    r = client.get("/api/links?limit=1000", headers=headers)
    assert r.status_code in (200, 422)


def test_get_own_link(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, alias="get-me")
    r = client.get(f"/api/links/{link['id']}", headers=headers)
    assert r.status_code == 200
    assert r.json()["code"] == "get-me"


def test_get_other_user_link_404(client):
    h1, _ = auth_headers(client, "u1@example.com")
    h2, _ = auth_headers(client, "u2@example.com")
    link = make_link(client, h1, alias="private-link")
    r = client.get(f"/api/links/{link['id']}", headers=h2)
    assert r.status_code == 404


def test_get_nonexistent_link_404(client):
    headers, _ = auth_headers(client)
    r = client.get("/api/links/999999", headers=headers)
    assert r.status_code == 404


def test_update_expires_and_max_clicks(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    r = client.patch(
        f"/api/links/{link['id']}",
        json={"expires_at": "2099-06-01T12:00:00Z", "max_clicks": 10},
        headers=headers,
    )
    assert r.status_code == 200
    assert r.json()["max_clicks"] == 10
    assert "2099-06-01" in r.json()["expires_at"]


def test_update_seller_fields(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    r = client.patch(
        f"/api/links/{link['id']}",
        json={"seller": {"title": "Phone", "price_bdt": 15000.50}},
        headers=headers,
    )
    assert r.status_code == 200
    assert r.json()["seller_title"] == "Phone"
    assert float(r.json()["seller_price_bdt"]) == 15000.50


def test_update_password_then_redirect_requires_it(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, alias="pw-update")
    r = client.patch(f"/api/links/{link['id']}", json={"password": "newpass"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["password_required"] is True
    r = client.get("/pw-update", follow_redirects=False)
    assert r.status_code == 401


def test_update_clear_password_with_empty_string(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, alias="pw-clear", password="secretpw")
    r = client.patch(f"/api/links/{link['id']}", json={"password": ""}, headers=headers)
    assert r.status_code == 200
    assert r.json()["password_required"] is False
    r = client.get("/pw-clear", follow_redirects=False)
    assert r.status_code == 302


def test_update_clear_expiry(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers, expires_at="2099-01-01T00:00:00Z")
    r = client.patch(f"/api/links/{link['id']}", json={"expires_at": None}, headers=headers)
    assert r.status_code == 200
    assert r.json()["expires_at"] is None


def test_update_max_clicks_zero_400(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    r = client.patch(f"/api/links/{link['id']}", json={"max_clicks": 0}, headers=headers)
    assert r.status_code == 400


def test_update_short_password_400(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    r = client.patch(f"/api/links/{link['id']}", json={"password": "ab"}, headers=headers)
    assert r.status_code == 400


def test_update_other_user_404(client):
    h1, _ = auth_headers(client, "u1@example.com")
    h2, _ = auth_headers(client, "u2@example.com")
    link = make_link(client, h1)
    r = client.patch(f"/api/links/{link['id']}", json={"max_clicks": 5}, headers=h2)
    assert r.status_code == 404


def test_update_nonexistent_404(client):
    headers, _ = auth_headers(client)
    r = client.patch("/api/links/999999", json={"max_clicks": 5}, headers=headers)
    assert r.status_code == 404


def test_delete_link_204(client):
    headers, _ = auth_headers(client)
    link = make_link(client, headers)
    r = client.delete(f"/api/links/{link['id']}", headers=headers)
    assert r.status_code == 204
    assert client.get(f"/api/links/{link['id']}", headers=headers).status_code == 404


def test_delete_other_user_404(client):
    h1, _ = auth_headers(client, "u1@example.com")
    h2, _ = auth_headers(client, "u2@example.com")
    link = make_link(client, h1)
    r = client.delete(f"/api/links/{link['id']}", headers=h2)
    assert r.status_code == 404
    assert client.get(f"/api/links/{link['id']}", headers=h1).status_code == 200


def test_delete_nonexistent_404(client):
    headers, _ = auth_headers(client)
    assert client.delete("/api/links/999999", headers=headers).status_code == 404


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/links"),
        ("POST", "/api/links"),
        ("GET", "/api/links/1"),
        ("PATCH", "/api/links/1"),
        ("DELETE", "/api/links/1"),
        ("GET", "/api/links/1/stats"),
        ("GET", "/api/links/1/qr"),
    ],
)
def test_links_endpoints_require_auth(client, method, path):
    kwargs = {}
    if method in ("POST", "PATCH"):
        kwargs["json"] = {"url": "https://example.com"} if method == "POST" else {"max_clicks": 5}
    r = client.request(method, path, **kwargs)
    assert r.status_code == 401, (method, path)
