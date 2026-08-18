"""Regression and expiration tests (URL-006, SCN-002, T044).

Expired -> non-redirect 410, analytics retained after expiry, non-expired still redirects.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.url_shortener.models import CreateUrlRequest


def _iso(dt):
    return dt.isoformat()


def test_expired_code_returns_410_but_keeps_analytics(service):
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    record = service.create(CreateUrlRequest(url="https://example.com/exp", expires_at=_iso(past)))
    # Redirect denied for expired code.
    from app.url_shortener.policy import ValidationError

    try:
        service.resolve(record.short_code)
        assert False, "expected expired redirect to fail"
    except ValidationError as exc:
        assert exc.status_code == 410
    # Analytics still retrievable.
    data = service.get_analytics(record.short_code)
    assert data["expired"] is True
    assert data["click_count"] == 0


def test_non_expired_code_still_redirects(service):
    future = datetime.now(timezone.utc) + timedelta(hours=1)
    record = service.create(CreateUrlRequest(url="https://example.com/live", expires_at=_iso(future)))
    resolved = service.resolve(record.short_code)
    assert resolved.original_url == "https://example.com/live"


def test_expired_code_returns_410_via_api(client):
    past = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    code = client.post("/api/urls", json={"url": "https://example.com/e", "expires_at": past}).json()["short_code"]
    assert client.get(f"/{code}").status_code == 410
    # Analytics endpoint still works after expiry.
    assert client.get(f"/api/urls/{code}/analytics").status_code == 200
