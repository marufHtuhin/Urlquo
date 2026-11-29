"""Admin role + admin panel (v2): /api/admin/* endpoints.

Contract under test:
- Six admin endpoints, all requiring an admin token:
  GET /api/admin/stats, GET /api/admin/users, GET /api/admin/users/{id},
  PATCH /api/admin/users/{id} ({is_active}), DELETE /api/admin/users/{id},
  GET /api/admin/links (?user_id= filter).
- Non-admin -> 403 on every admin endpoint; no token -> 401.
- Admins cannot deactivate or delete themselves or another admin (400).
- Deleting a user removes their reset tokens, clicks and links too
  (explicit ordered deletes — no DB cascade reliance).
- Deactivated users cannot log in and their existing tokens are rejected.
- List endpoints follow the paginated envelope {items, total, page, page_size}.
"""
from __future__ import annotations

from app.models import Click, Link, PasswordResetToken, User
from conftest import admin_headers, auth_headers, make_admin, make_link, register

PASSWORD = "secret123"


def _admin(client, db, email="admin@example.com"):
    return admin_headers(client, db, email=email)


# --- auth gates --------------------------------------------------------------

def test_admin_stats_401_anon(client):
    assert client.get("/api/admin/stats").status_code == 401


def test_admin_stats_403_non_admin(client):
    headers, _ = auth_headers(client, "user@example.com", PASSWORD)
    assert client.get("/api/admin/stats", headers=headers).status_code == 403


def test_admin_all_endpoints_gate_non_admin(client):
    headers, _ = auth_headers(client, "user@example.com", PASSWORD)
    for method, path in [
        ("get", "/api/admin/stats"),
        ("get", "/api/admin/users"),
        ("get", "/api/admin/users/1"),
        ("patch", "/api/admin/users/1"),
        ("delete", "/api/admin/users/1"),
        ("get", "/api/admin/links"),
    ]:
        kwargs = {"headers": headers}
        if method == "patch":
            kwargs["json"] = {"is_active": False}
        r = getattr(client, method)(path, **kwargs)
        assert r.status_code == 403, (method, path, r.status_code)


def test_admin_all_endpoints_gate_anon(client):
    for method, path in [
        ("get", "/api/admin/stats"),
        ("get", "/api/admin/users"),
        ("get", "/api/admin/users/1"),
        ("patch", "/api/admin/users/1"),
        ("delete", "/api/admin/users/1"),
        ("get", "/api/admin/links"),
    ]:
        kwargs = {}
        if method == "patch":
            kwargs["json"] = {"is_active": False}
        r = getattr(client, method)(path, **kwargs)
        assert r.status_code == 401, (method, path, r.status_code)


# --- stats -------------------------------------------------------------------

def test_admin_stats_counts(client, db):
    headers, _ = _admin(client, db)
    h1, _ = auth_headers(client, "u1@example.com", PASSWORD)
    register(client, "u2@example.com", PASSWORD)
    make_link(client, h1, url="https://example.com/a")
    make_link(client, h1, url="https://example.com/b")

    r = client.get("/api/admin/stats", headers=headers)

    assert r.status_code == 200
    body = r.json()
    # 3 users: admin + u1 + u2. 2 links, 0 clicks.
    assert body["total_users"] == 3
    assert body["total_links"] == 2
    assert body["total_clicks"] == 0
    assert body["links_last_30_days"] == 2


def test_admin_stats_clicks_counted(client, db):
    headers, admin = _admin(client, db)
    h1, _ = auth_headers(client, "u1@example.com", PASSWORD)
    link = make_link(client, h1, url="https://example.com/a")
    # Two recorded clicks via the public redirect.
    assert client.get(f"/{link['code']}", follow_redirects=False).status_code == 302
    assert client.get(f"/{link['code']}", follow_redirects=False).status_code == 302

    body = client.get("/api/admin/stats", headers=headers).json()
    assert body["total_clicks"] == 2


# --- users list --------------------------------------------------------------

def test_admin_users_list_envelope_and_search(client, db):
    headers, _ = _admin(client, db)
    register(client, "alice@example.com", PASSWORD)
    register(client, "bob@example.com", PASSWORD)
    register(client, "alice2@example.com", PASSWORD)

    r = client.get("/api/admin/users", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == {"items", "total", "page", "page_size"}
    assert body["total"] == 4  # admin + 3 users
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert len(body["items"]) == 4
    item = body["items"][0]
    assert set(item.keys()) == {
        "id", "email", "is_active", "is_admin", "created_at",
        "link_count", "click_count",
    }

    # Search matches email substring.
    r = client.get("/api/admin/users?q=alice", headers=headers)
    body = r.json()
    assert body["total"] == 2
    assert {u["email"] for u in body["items"]} == {
        "alice@example.com", "alice2@example.com",
    }

    # Search with no match.
    r = client.get("/api/admin/users?q=zzz-no-such", headers=headers)
    assert r.json()["total"] == 0


def test_admin_users_list_pagination(client, db):
    headers, _ = _admin(client, db)
    for i in range(5):
        register(client, f"u{i}@example.com", PASSWORD)

    page1 = client.get("/api/admin/users?skip=0&limit=2", headers=headers).json()
    assert page1["total"] == 6
    assert page1["page"] == 1
    assert page1["page_size"] == 2
    assert len(page1["items"]) == 2

    page2 = client.get("/api/admin/users?skip=2&limit=2", headers=headers).json()
    assert page2["page"] == 2
    assert len(page2["items"]) == 2
    assert {u["id"] for u in page1["items"]}.isdisjoint({u["id"] for u in page2["items"]})

    page3 = client.get("/api/admin/users?skip=4&limit=2", headers=headers).json()
    assert page3["page"] == 3
    assert len(page3["items"]) == 2


def test_admin_user_detail_includes_links(client, db):
    headers, _ = _admin(client, db)
    h1, d1 = auth_headers(client, "u1@example.com", PASSWORD)
    link = make_link(client, h1, url="https://example.com/a")
    assert client.get(f"/{link['code']}", follow_redirects=False).status_code == 302

    r = client.get(f"/api/admin/users/{d1['user']['id']}", headers=headers)

    assert r.status_code == 200
    body = r.json()
    assert body["email"] == "u1@example.com"
    assert body["link_count"] == 1
    assert body["click_count"] == 1
    assert len(body["links"]) == 1
    assert body["links"][0]["code"] == link["code"]
    assert body["links"][0]["click_count"] == 1


def test_admin_user_detail_404(client, db):
    headers, _ = _admin(client, db)
    assert client.get("/api/admin/users/99999", headers=headers).status_code == 404


# --- activate / deactivate ---------------------------------------------------

def test_admin_deactivate_user_blocks_login_and_token(client, db):
    headers, _ = _admin(client, db)
    user_headers, data = auth_headers(client, "u1@example.com", PASSWORD)
    user_id = data["user"]["id"]
    assert client.get("/api/auth/me", headers=user_headers).status_code == 200

    r = client.patch(
        f"/api/admin/users/{user_id}",
        json={"is_active": False},
        headers=headers,
    )
    assert r.status_code == 200
    assert r.json()["is_active"] is False

    # Login fails...
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "u1@example.com", "password": PASSWORD},
        ).status_code
        == 401
    )
    # ...and the existing token is rejected.
    assert client.get("/api/auth/me", headers=user_headers).status_code == 401

    # Reactivate: login works again.
    r = client.patch(
        f"/api/admin/users/{user_id}",
        json={"is_active": True},
        headers=headers,
    )
    assert r.status_code == 200
    assert r.json()["is_active"] is True
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "u1@example.com", "password": PASSWORD},
        ).status_code
        == 200
    )


def test_admin_self_deactivate_400(client, db):
    headers, admin = _admin(client, db)
    r = client.patch(
        f"/api/admin/users/{admin['user']['id']}",
        json={"is_active": False},
        headers=headers,
    )
    assert r.status_code == 400


def test_admin_change_other_admin_status_400(client, db):
    headers, _ = _admin(client, db, "admin@example.com")
    make_admin(client, db, "admin2@example.com")
    other = db.query(User).filter(User.email == "admin2@example.com").first()
    r = client.patch(
        f"/api/admin/users/{other.id}",
        json={"is_active": False},
        headers=headers,
    )
    assert r.status_code == 400


# --- delete ------------------------------------------------------------------

def test_admin_delete_user_removes_links_clicks_and_tokens(client, db):
    headers, _ = _admin(client, db)
    h1, d1 = auth_headers(client, "u1@example.com", PASSWORD)
    user_id = d1["user"]["id"]
    link = make_link(client, h1, url="https://example.com/a")
    assert client.get(f"/{link['code']}", follow_redirects=False).status_code == 302
    # A reset token row for the user.
    client.post("/api/auth/forgot-password", json={"email": "u1@example.com"})
    assert db.query(PasswordResetToken).filter_by(user_id=user_id).count() == 1
    assert db.query(Link).filter_by(user_id=user_id).count() == 1
    assert db.query(Click).count() == 1

    r = client.delete(f"/api/admin/users/{user_id}", headers=headers)

    assert r.status_code == 204
    assert db.query(User).filter_by(id=user_id).first() is None
    assert db.query(Link).filter_by(user_id=user_id).count() == 0
    assert db.query(Click).count() == 0
    assert db.query(PasswordResetToken).filter_by(user_id=user_id).count() == 0
    # The short code is gone too.
    assert client.get(f"/{link['code']}", follow_redirects=False).status_code == 404


def test_admin_self_delete_400(client, db):
    headers, admin = _admin(client, db)
    r = client.delete(f"/api/admin/users/{admin['user']['id']}", headers=headers)
    assert r.status_code == 400


def test_admin_delete_other_admin_400(client, db):
    headers, _ = _admin(client, db, "admin@example.com")
    make_admin(client, db, "admin2@example.com")
    other = db.query(User).filter(User.email == "admin2@example.com").first()
    r = client.delete(f"/api/admin/users/{other.id}", headers=headers)
    assert r.status_code == 400


def test_admin_delete_404(client, db):
    headers, _ = _admin(client, db)
    assert client.delete("/api/admin/users/99999", headers=headers).status_code == 404


# --- links -------------------------------------------------------------------

def test_admin_links_list_and_user_filter(client, db):
    headers, _ = _admin(client, db)
    h1, d1 = auth_headers(client, "u1@example.com", PASSWORD)
    h2, d2 = auth_headers(client, "u2@example.com", PASSWORD)
    make_link(client, h1, url="https://example.com/a")
    make_link(client, h2, url="https://example.com/b")

    r = client.get("/api/admin/links", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert body["page"] == 1
    item = body["items"][0]
    assert item["owner_email"] in ("u1@example.com", "u2@example.com")
    assert item["short_url"].endswith(f"/{item['code']}")

    # Filter by user.
    r = client.get(f"/api/admin/links?user_id={d1['user']['id']}", headers=headers)
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["owner_email"] == "u1@example.com"
    assert body["items"][0]["user_id"] == d1["user"]["id"]

    # Pagination.
    r = client.get("/api/admin/links?skip=0&limit=1", headers=headers)
    assert len(r.json()["items"]) == 1
    assert r.json()["total"] == 2


def test_admin_links_read_only_for_non_admin(client):
    # Non-admins cannot even list (403); there is no write endpoint at all.
    headers, _ = auth_headers(client, "user@example.com", PASSWORD)
    assert client.get("/api/admin/links", headers=headers).status_code == 403


# --- cross-user isolation (admin sees all, users see only own) ---------------

def test_regular_user_cannot_see_other_users_links(client, db):
    _admin(client, db)
    h1, _ = auth_headers(client, "u1@example.com", PASSWORD)
    h2, _ = auth_headers(client, "u2@example.com", PASSWORD)
    link = make_link(client, h1, url="https://example.com/a")

    # u2 cannot fetch u1's link.
    assert client.get(f"/api/links/{link['id']}", headers=h2).status_code == 404
    # u2's own list is empty.
    assert client.get("/api/links", headers=h2).json() == []
