"""Caching layer behind an interface (US3 / SCN-003). No API contract change.

A simple in-memory LRU-ish cache for hot short-code lookups. It sits behind the
`Cache` protocol so it can be replaced by Redis/etc. later (Constitution VII/XXI)
without touching the API surface.
"""
from __future__ import annotations

from collections import OrderedDict
from typing import Optional, Protocol

from app.url_shortener.models import UrlRecord


class Cache(Protocol):
    def get(self, key: str) -> Optional[UrlRecord]: ...
    def set(self, key: str, value: UrlRecord) -> None: ...
    def invalidate(self, key: str) -> None: ...


class InMemoryCache:
    def __init__(self, capacity: int = 128) -> None:
        self.capacity = capacity
        self._store: "OrderedDict[str, UrlRecord]" = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Optional[UrlRecord]:
        if key in self._store:
            self._store.move_to_end(key)
            self.hits += 1
            return self._store[key]
        self.misses += 1
        return None

    def set(self, key: str, value: UrlRecord) -> None:
        self._store[key] = value
        self._store.move_to_end(key)
        while len(self._store) > self.capacity:
            self._store.popitem(last=False)

    def invalidate(self, key: str) -> None:
        self._store.pop(key, None)
