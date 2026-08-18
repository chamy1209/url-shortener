"""UrlPolicy: validate creation and redirect (data-model.md §A1 validation rules)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from app.url_shortener.models import UrlRecord

_ALIAS_RE = re.compile(r"^[A-Za-z0-9_-]{3,64}$")
_RESERVED_ALIASES = {"health", "api", "admin", "static"}


@dataclass
class ValidationError(Exception):
    message: str
    status_code: int = 400


class UrlPolicy:
    def __init__(self, service_host: str = "localhost:8000") -> None:
        self.service_host = service_host

    def validate_creation(self, url: str, custom_alias: str | None = None) -> None:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise ValidationError("URL must use http or https scheme")
        if not parsed.netloc:
            raise ValidationError("URL must include a host")
        # Loop prevention: reject URLs pointing back into the shortener.
        if parsed.netloc == self.service_host:
            raise ValidationError("URL must not point back into the shortener")
        if custom_alias is not None:
            if not _ALIAS_RE.match(custom_alias):
                raise ValidationError("custom alias contains disallowed characters")
            if custom_alias.lower() in _RESERVED_ALIASES:
                raise ValidationError("custom alias is reserved", status_code=409)

    def validate_redirect(self, record: UrlRecord) -> None:
        """Raise 410 if the record must not redirect (inactive or expired, URL-006)."""
        if not record.active:
            raise ValidationError("short code has been deactivated", status_code=410)
        if record.is_expired():
            raise ValidationError("short code has expired", status_code=410)
