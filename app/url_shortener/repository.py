"""SQLite UrlRepository (data-model.md §A1, §C). Unique short_code constraint."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Optional

from app.url_shortener.models import UrlRecord


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def _dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    d = datetime.fromisoformat(value)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


class DuplicateShortCode(ValueError):
    """Raised when a short_code (e.g. custom alias) already exists."""


class UrlRepository:
    def __init__(self, db_path: str = "./app.db") -> None:
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS url_record (
                    id TEXT PRIMARY KEY,
                    short_code TEXT UNIQUE NOT NULL,
                    original_url TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT,
                    active INTEGER NOT NULL DEFAULT 1,
                    click_count INTEGER NOT NULL DEFAULT 0,
                    last_accessed_at TEXT,
                    metadata TEXT
                )"""
            )

    def _row_to_record(self, row: sqlite3.Row) -> UrlRecord:
        return UrlRecord(
            id=row["id"],
            short_code=row["short_code"],
            original_url=row["original_url"],
            created_at=_dt(row["created_at"]),
            expires_at=_dt(row["expires_at"]),
            active=bool(row["active"]),
            click_count=row["click_count"],
            last_accessed_at=_dt(row["last_accessed_at"]),
            metadata=json.loads(row["metadata"]) if row["metadata"] else {},
        )

    def exists(self, short_code: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM url_record WHERE short_code = ?", (short_code,)
            ).fetchone()
            return row is not None

    def create(self, record: UrlRecord) -> UrlRecord:
        try:
            with self._connect() as conn:
                conn.execute(
                    """INSERT INTO url_record
                       (id, short_code, original_url, created_at, expires_at, active, click_count, last_accessed_at, metadata)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        record.id,
                        record.short_code,
                        record.original_url,
                        _iso(record.created_at),
                        _iso(record.expires_at),
                        int(record.active),
                        record.click_count,
                        _iso(record.last_accessed_at),
                        json.dumps(record.metadata),
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateShortCode(record.short_code) from exc
        return record

    def find_by_code(self, short_code: str) -> Optional[UrlRecord]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM url_record WHERE short_code = ?", (short_code,)
            ).fetchone()
            return self._row_to_record(row) if row else None

    def update(self, record: UrlRecord) -> UrlRecord:
        with self._connect() as conn:
            conn.execute(
                """UPDATE url_record SET
                       original_url = ?, expires_at = ?, active = ?,
                       click_count = ?, last_accessed_at = ?, metadata = ?
                   WHERE short_code = ?""",
                (
                    record.original_url,
                    _iso(record.expires_at),
                    int(record.active),
                    record.click_count,
                    _iso(record.last_accessed_at),
                    json.dumps(record.metadata),
                    record.short_code,
                ),
            )
        return record

    def deactivate(self, short_code: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE url_record SET active = 0 WHERE short_code = ?", (short_code,)
            )
            return cur.rowcount > 0

    def list(self) -> list[UrlRecord]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM url_record ORDER BY created_at").fetchall()
            return [self._row_to_record(r) for r in rows]
