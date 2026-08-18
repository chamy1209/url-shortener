"""AnalyticsRecorder (URL-003). Records redirects and reports analytics."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app.url_shortener.models import UrlRecord
from app.url_shortener.repository import UrlRepository


class AnalyticsRecorder:
    def __init__(self, repo: UrlRepository) -> None:
        self.repo = repo

    def record_redirect(self, record: UrlRecord) -> UrlRecord:
        record.click_count += 1
        record.last_accessed_at = datetime.now(timezone.utc)
        self.repo.update(record)
        return record

    def get_analytics(self, short_code: str) -> Optional[dict]:
        record = self.repo.find_by_code(short_code)
        if record is None:
            return None
        return {
            "short_code": record.short_code,
            "created_at": record.created_at.isoformat(),
            "click_count": record.click_count,
            "last_accessed_at": record.last_accessed_at.isoformat()
            if record.last_accessed_at
            else None,
            "expired": record.is_expired(),
            "active": record.active,
        }
