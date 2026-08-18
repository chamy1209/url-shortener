"""FastAPI endpoints for the URL shortener (spec §13, contracts/url-shortener-openapi.yaml)."""
from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse, RedirectResponse

from app.url_shortener.models import Analytics, CreateUrlRequest, CreateUrlResponse
from app.url_shortener.policy import ValidationError
from app.url_shortener.service import UrlShortenerService


def create_app(service: Optional[UrlShortenerService] = None) -> FastAPI:
    svc = service or UrlShortenerService()
    app = FastAPI(title="URL Shortener Service", version="1.0.0")

    def _error(exc: ValidationError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.message})

    @app.post("/api/urls", status_code=201, response_model=CreateUrlResponse)
    def create_url(req: CreateUrlRequest) -> Response:
        try:
            record = svc.create(req)
        except ValidationError as exc:
            return _error(exc)
        body = CreateUrlResponse(
            short_code=record.short_code,
            short_url=svc.short_url(record.short_code),
            original_url=record.original_url,
            created_at=record.created_at.isoformat(),
            expires_at=record.expires_at.isoformat() if record.expires_at else None,
        )
        return JSONResponse(status_code=201, content=body.model_dump())

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/urls/{short_code}/analytics", response_model=Analytics)
    def analytics(short_code: str) -> Response:
        try:
            data = svc.get_analytics(short_code)
        except ValidationError as exc:
            return _error(exc)
        return JSONResponse(status_code=200, content=data)

    @app.delete("/api/urls/{short_code}", status_code=204)
    def delete_url(short_code: str) -> Response:
        try:
            svc.deactivate(short_code)
        except ValidationError as exc:
            return _error(exc)
        return Response(status_code=204)

    @app.get("/{short_code}")
    def redirect(short_code: str) -> Response:
        try:
            record = svc.resolve(short_code)
        except ValidationError as exc:
            return _error(exc)
        return RedirectResponse(url=record.original_url, status_code=307)

    return app


app = create_app()
