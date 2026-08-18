"""Shared fixtures for application tests: isolated service + FastAPI test client."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.url_shortener.api import create_app
from app.url_shortener.analytics import AnalyticsRecorder
from app.url_shortener.repository import UrlRepository
from app.url_shortener.service import UrlShortenerService


@pytest.fixture()
def service(tmp_path):
    db = str(tmp_path / "app.db")
    repo = UrlRepository(db_path=db)
    return UrlShortenerService(repo=repo, analytics=AnalyticsRecorder(repo))


@pytest.fixture()
def client(service):
    return TestClient(create_app(service), follow_redirects=False)
