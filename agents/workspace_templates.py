"""Source templates the ImplementationAgent generates into a run workspace.

These are the *engineering workload* the agents actually produce on disk. They are
intentionally small, self-contained (stdlib only), and independent of the main app so a
run can create/modify/test them in an isolated workspace under ./.runs/<run_id>/.
"""
from __future__ import annotations

# --- Greenfield: a minimal functional shortener ---

SHORTENER_CORRECT = '''\
"""Generated URL shortener core (greenfield)."""


class ExpiredError(Exception):
    pass


CLICK_INCREMENT = 1


class Shortener:
    def __init__(self):
        self._store = {}
        self._seq = 0

    def create(self, url, expires_at=None):
        self._seq += 1
        code = "c%05d" % self._seq
        self._store[code] = {"url": url, "clicks": 0, "expires_at": expires_at}
        return code

    def resolve(self, code, now=0):
        rec = self._store[code]
        rec["clicks"] += CLICK_INCREMENT
        return rec["url"]

    def analytics(self, code):
        return dict(self._store[code])
'''

# Buggy variant: analytics never increments (CLICK_INCREMENT = 0). Used to demonstrate a
# real failing test -> repair -> passing test cycle.
SHORTENER_BUGGY = SHORTENER_CORRECT.replace("CLICK_INCREMENT = 1", "CLICK_INCREMENT = 0")

TEST_GREENFIELD = '''\
from shortener import Shortener


def test_create_and_resolve():
    s = Shortener()
    code = s.create("https://example.com/x")
    assert s.resolve(code) == "https://example.com/x"
    assert s.analytics(code)["clicks"] == 1


def test_distinct_codes_for_duplicate_urls():
    s = Shortener()
    a = s.create("https://example.com/dup")
    b = s.create("https://example.com/dup")
    assert a != b
'''

# --- Brownfield: add optional expiration by MODIFYING the resolve method ---

SHORTENER_WITH_EXPIRY = SHORTENER_CORRECT.replace(
    '''    def resolve(self, code, now=0):
        rec = self._store[code]
        rec["clicks"] += CLICK_INCREMENT
        return rec["url"]''',
    '''    def resolve(self, code, now=0):
        rec = self._store[code]
        if rec["expires_at"] is not None and now >= rec["expires_at"]:
            raise ExpiredError(code)
        rec["clicks"] += CLICK_INCREMENT
        return rec["url"]''',
)

TEST_BROWNFIELD = '''\
import pytest
from shortener import Shortener, ExpiredError


def test_expired_code_raises():
    s = Shortener()
    code = s.create("https://example.com/e", expires_at=10)
    with pytest.raises(ExpiredError):
        s.resolve(code, now=20)


def test_non_expired_still_resolves():
    s = Shortener()
    code = s.create("https://example.com/live", expires_at=100)
    assert s.resolve(code, now=10) == "https://example.com/live"
'''
