"""UrlRecord plus request/response models (data-model.md §A1)."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_dt(value: Optional[str | datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@dataclass
class UrlRecord:
    original_url: str
    short_code: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=_now)
    expires_at: Optional[datetime] = None
    active: bool = True
    click_count: int = 0
    last_accessed_at: Optional[datetime] = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def is_expired(self, now: Optional[datetime] = None) -> bool:
        if self.expires_at is None:
            return False
        return (now or _now()) >= self.expires_at

    def redirectable(self, now: Optional[datetime] = None) -> bool:
        return self.active and not self.is_expired(now)


class CreateUrlRequest(BaseModel):
    url: str
    custom_alias: Optional[str] = Field(default=None)
    expires_at: Optional[str] = Field(default=None)


class CreateUrlResponse(BaseModel):
    short_code: str
    short_url: str
    original_url: str
    created_at: str
    expires_at: Optional[str] = None


class Analytics(BaseModel):
    short_code: str
    created_at: str
    click_count: int
    last_accessed_at: Optional[str] = None
    expired: bool
    active: bool


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None


def parse_expiry(value: Optional[str]) -> Optional[datetime]:
    return _parse_dt(value)
