"""Health / root endpoint tests."""
import pytest


def test_root_ok(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_root_has_app_info(client):
    r = client.get("/")
    body = r.json()
    assert body["app"] == "Urlquo"
    assert "version" in body


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_head(client):
    r = client.head("/health")
    assert r.status_code == 200


def test_root_head(client):
    r = client.head("/")
    assert r.status_code == 200


@pytest.mark.parametrize("method", ["head"])
def test_health_head_has_no_body(client, method):
    r = client.request(method, "/health")
    assert r.status_code == 200
    assert r.content == b""


def test_unknown_api_route_404(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404


def test_unknown_short_code_404(client):
    r = client.get("/nosuchcode123", follow_redirects=False)
    assert r.status_code == 404
    assert r.json()["detail"] == "Link not found"
