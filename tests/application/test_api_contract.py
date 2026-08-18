"""Contract test for create/redirect/analytics/health (URL-001..005, T032)."""
from __future__ import annotations


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_create_returns_201_with_short_code(client):
    resp = client.post("/api/urls", json={"url": "https://example.com/a/long/path"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["short_code"]
    assert body["short_url"].endswith(body["short_code"])
    assert body["original_url"] == "https://example.com/a/long/path"


def test_redirect_returns_307(client):
    code = client.post("/api/urls", json={"url": "https://example.com/x"}).json()["short_code"]
    resp = client.get(f"/{code}")
    assert resp.status_code == 307
    assert resp.headers["location"] == "https://example.com/x"


def test_analytics_tracks_clicks(client):
    code = client.post("/api/urls", json={"url": "https://example.com/y"}).json()["short_code"]
    client.get(f"/{code}")
    client.get(f"/{code}")
    data = client.get(f"/api/urls/{code}/analytics").json()
    assert data["click_count"] == 2
    assert data["last_accessed_at"] is not None
    assert data["active"] is True


def test_delete_then_redirect_returns_410(client):
    code = client.post("/api/urls", json={"url": "https://example.com/z"}).json()["short_code"]
    assert client.delete(f"/api/urls/{code}").status_code == 204
    assert client.get(f"/{code}").status_code == 410


def test_unknown_code_returns_404(client):
    assert client.get("/doesnotexist").status_code == 404
    assert client.get("/api/urls/doesnotexist/analytics").status_code == 404
