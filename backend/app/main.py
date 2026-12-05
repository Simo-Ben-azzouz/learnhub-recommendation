from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.admin.router import router as admin_router
from app.auth.router import router as auth_router
from app.catalog.covers import cover_etag, render_cover
from app.catalog.models import Category, Course
from app.catalog.router import router as catalog_router
from app.core.config import get_settings
from app.core.logging import configure_logging, set_request_id
from app.db.session import get_db
from app.learning.router import router as learning_router
from app.recommendations.router import router as recommendations_router

API_VERSION = "1.0.0"
logger = logging.getLogger("learnhub.api")

settings = get_settings()
configure_logging(settings.log_level)


class HealthResponse(BaseModel):
    status: str
    database: str
    version: str


def create_app() -> FastAPI:
    if settings.environment != "development":
        if settings.jwt_secret.startswith("dev-only") or len(settings.jwt_secret) < 32:
            raise RuntimeError(
                "JWT_SECRET doit être défini hors développement (32 caractères min.)"
            )
        if not settings.cookie_secure:
            raise RuntimeError("COOKIE_SECURE=true est requis hors développement (HTTPS)")

    app = FastAPI(
        title="LearnHub API",
        version=API_VERSION,
        description="Catalogue, apprentissage, recommandation et administration.",
        docs_url="/docs",
        redoc_url=None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = (request.headers.get("x-request-id") or uuid.uuid4().hex)[:64]
        set_request_id(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "api.error", extra={"method": request.method, "path": request.url.path}
            )
            raise
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            if request.url.path != "/health":
                logger.info(
                    "http.request",
                    extra={
                        "method": request.method,
                        "path": request.url.path,
                        "duration_ms": duration_ms,
                    },
                )
        response.headers["x-request-id"] = request_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        if request.url.path.startswith("/api/v1/auth"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.middleware("http")
    async def origin_guard(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            if origin and origin not in settings.cors_origins:
                return JSONResponse(
                    status_code=403,
                    content={
                        "code": "origin_not_allowed",
                        "message": "Origine non autorisée.",
                        "details": None,
                    },
                )
        return await call_next(request)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail
        if isinstance(detail, dict) and "code" in detail:
            content = {
                "code": detail["code"],
                "message": detail.get("message", ""),
                "details": detail.get("details"),
            }
        else:
            content = {"code": "http_error", "message": str(detail), "details": None}
        return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "code": "validation_error",
                "message": "Requête invalide.",
                "details": jsonable_encoder(exc.errors()),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("api.error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={
                "code": "internal_error",
                "message": "Une erreur interne est survenue.",
                "details": None,
            },
        )

    @app.get("/health", response_model=HealthResponse, tags=["système"])
    def health(db: Annotated[Session, Depends(get_db)]) -> HealthResponse:
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            logger.error("health.database_unavailable", exc_info=exc)
            raise HTTPException(
                status_code=503,
                detail={"code": "database_unavailable", "message": "Base de données indisponible."},
            ) from exc
        return HealthResponse(status="ok", database="ok", version=API_VERSION)

    @app.get(
        "/api/v1/covers/{slug}.svg",
        response_class=Response,
        tags=["catalogue"],
        summary="Couverture SVG déterministe d'un cours",
    )
    def course_cover(
        slug: str, request: Request, db: Annotated[Session, Depends(get_db)]
    ) -> Response:
        row = db.execute(
            select(Course.slug, Course.title, Category.name, Category.color)
            .join(Category, Category.id == Course.category_id)
            .where(Course.slug == slug)
        ).first()
        if row is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "course_not_found", "message": "Cours introuvable."},
            )

        etag = cover_etag(row.slug, row.color)
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304, headers={"ETag": etag})

        svg = render_cover(slug=row.slug, title=row.title, category_name=row.name, color=row.color)
        return Response(
            content=svg,
            media_type="image/svg+xml",
            headers={
                "ETag": etag,
                "Cache-Control": "public, max-age=31536000, immutable",
                "X-Content-Type-Options": "nosniff",
            },
        )

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(catalog_router, prefix="/api/v1")
    app.include_router(learning_router, prefix="/api/v1")
    app.include_router(recommendations_router, prefix="/api/v1")
    app.include_router(admin_router, prefix="/api/v1")

    return app


app = create_app()
