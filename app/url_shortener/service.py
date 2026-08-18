"""Application service wiring (data-model.md §A, spec §13).

Create always mints a NEW short code per request (research.md D4) unless a custom
alias is supplied. Integrates an optional cache for hot lookups (US3, no contract change).
"""
from __future__ import annotations

import time
from datetime import datetime
from typing import Optional

from app.url_shortener.analytics import AnalyticsRecorder
from app.url_shortener.cache import Cache, InMemoryCache
from app.url_shortener.generator import ShortCodeGenerator
from app.url_shortener.models import (
    CreateUrlRequest,
    UrlRecord,
    parse_expiry,
)
from app.url_shortener.policy import UrlPolicy, ValidationError
from app.url_shortener.repository import DuplicateShortCode, UrlRepository


class UrlShortenerService:
    def __init__(
        self,
        repo: Optional[UrlRepository] = None,
        generator: Optional[ShortCodeGenerator] = None,
        policy: Optional[UrlPolicy] = None,
        analytics: Optional[AnalyticsRecorder] = None,
        cache: Optional[Cache] = None,
        base_url: str = "http://localhost:8000",
    ) -> None:
        self.repo = repo or UrlRepository()
        self.generator = generator or ShortCodeGenerator()
        self.policy = policy or UrlPolicy()
        self.analytics = analytics or AnalyticsRecorder(self.repo)
        self.cache = cache if cache is not None else InMemoryCache()
        self.base_url = base_url.rstrip("/")
        # Popularity tracking for SCN-003 (thresholds supplied by human, not hard-coded).
        self.redirect_latencies_ms: list[float] = []
        self.popularity: dict[str, int] = {}

    def create(self, req: CreateUrlRequest) -> UrlRecord:
        self.policy.validate_creation(req.url, req.custom_alias)
        expires_at = parse_expiry(req.expires_at)
        if req.custom_alias:
            short_code = req.custom_alias
            if self.repo.exists(short_code):
                raise ValidationError("custom alias already in use", status_code=409)
        else:
            short_code = self.generator.generate(exists=self.repo.exists)
        record = UrlRecord(
            original_url=req.url, short_code=short_code, expires_at=expires_at
        )
        try:
            self.repo.create(record)
        except DuplicateShortCode as exc:
            raise ValidationError("custom alias already in use", status_code=409) from exc
        return record

    def resolve(self, short_code: str) -> UrlRecord:
        """Resolve a code for redirect: validates redirectability and records analytics."""
        start = time.perf_counter()
        record = self.cache.get(short_code) if self.cache else None
        if record is None:
            record = self.repo.find_by_code(short_code)
            if record is None:
                raise ValidationError("unknown short code", status_code=404)
        self.policy.validate_redirect(record)
        record = self.analytics.record_redirect(record)
        if self.cache:
            self.cache.set(short_code, record)
        self.popularity[short_code] = self.popularity.get(short_code, 0) + 1
        self.redirect_latencies_ms.append((time.perf_counter() - start) * 1000)
        return record

    def get_analytics(self, short_code: str) -> dict:
        data = self.analytics.get_analytics(short_code)
        if data is None:
            raise ValidationError("unknown short code", status_code=404)
        return data

    def deactivate(self, short_code: str) -> None:
        record = self.repo.find_by_code(short_code)
        if record is None:
            raise ValidationError("unknown short code", status_code=404)
        self.repo.deactivate(short_code)
        if self.cache:
            self.cache.invalidate(short_code)

    def short_url(self, short_code: str) -> str:
        return f"{self.base_url}/{short_code}"
