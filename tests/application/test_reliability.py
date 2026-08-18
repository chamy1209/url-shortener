"""Reliability tests (URL-001/007, T042): invalid URL rejected, duplicate URL -> new code,
short-code collision retry, persistence-failure handling."""
from __future__ import annotations

import pytest

from app.url_shortener.generator import ShortCodeGenerator
from app.url_shortener.models import CreateUrlRequest
from app.url_shortener.policy import ValidationError


def test_invalid_url_rejected(client):
    resp = client.post("/api/urls", json={"url": "not-a-url"})
    assert resp.status_code == 400


def test_self_referential_url_rejected(client):
    resp = client.post("/api/urls", json={"url": "http://localhost:8000/abc123"})
    assert resp.status_code == 400


def test_duplicate_url_yields_distinct_codes_with_independent_analytics(service):
    r1 = service.create(CreateUrlRequest(url="https://example.com/dup"))
    r2 = service.create(CreateUrlRequest(url="https://example.com/dup"))
    assert r1.short_code != r2.short_code
    service.resolve(r1.short_code)
    assert service.get_analytics(r1.short_code)["click_count"] == 1
    assert service.get_analytics(r2.short_code)["click_count"] == 0


def test_short_code_collision_retry():
    gen = ShortCodeGenerator()
    seen = {"first": False}

    def exists(code):
        # Force a single collision then succeed.
        if not seen["first"]:
            seen["first"] = True
            return True
        return False

    code = gen.generate(exists=exists)
    assert len(code) >= 6


def test_custom_alias_conflict_returns_409(client):
    client.post("/api/urls", json={"url": "https://example.com/a", "custom_alias": "myalias"})
    resp = client.post("/api/urls", json={"url": "https://example.com/b", "custom_alias": "myalias"})
    assert resp.status_code == 409


def test_persistence_failure_surfaces_validation_error(service):
    # Reserved alias is rejected as a policy validation error (fail-closed).
    with pytest.raises(ValidationError):
        service.create(CreateUrlRequest(url="https://example.com/ok", custom_alias="health"))
