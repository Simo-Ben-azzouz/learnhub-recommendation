from __future__ import annotations

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Request, Response
from sqlalchemy import delete, select

from app.auth.dependencies import CurrentUser, DbDep
from app.auth.models import UserInterest
from app.auth.schemas import (
    AuthResponse,
    InterestsRequest,
    LoginRequest,
    RegisterRequest,
    UserOut,
)
from app.auth.service import (
    authenticate,
    build_auth_response,
    build_user_out,
    create_user,
    set_auth_cookie,
)
from app.catalog.models import Category
from app.core.config import get_settings
from app.core.errors import api_error
from app.core.security import login_throttle
from app.recommendations.cache import invalidate_user

logger = logging.getLogger("learnhub.auth")
router = APIRouter(prefix="/auth", tags=["authentification"])
settings = get_settings()


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=201,
    summary="Créer un compte apprenant",
)
def register(payload: RegisterRequest, response: Response, db: DbDep) -> AuthResponse:
    user = create_user(
        db,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
    )
    auth = build_auth_response(db, user)
    set_auth_cookie(response, auth.token)
    logger.info("auth.register", extra={"user_id": user.id})
    return auth


@router.post("/login", response_model=AuthResponse, summary="Se connecter")
def login(
    payload: LoginRequest,
    response: Response,
    request: Request,
    db: DbDep,
) -> AuthResponse:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    client = forwarded or (request.client.host if request.client is not None else "unknown")
    throttle_key = f"{client}:{payload.email.strip().lower()}"
    if not login_throttle.allowed(throttle_key):
        logger.warning("auth.login.throttled")
        raise api_error(
            429,
            "too_many_attempts",
            "Trop de tentatives de connexion. Réessayez dans quelques minutes.",
            {"retry_after_seconds": int(login_throttle.window_seconds)},
        )

    user = authenticate(db, payload.email, payload.password)
    if user is None:
        login_throttle.record_failure(throttle_key)
        logger.warning("auth.login.failed")
        raise api_error(401, "invalid_credentials", "E-mail ou mot de passe incorrect.")

    login_throttle.reset(throttle_key)
    user.last_login_at = datetime.now(UTC)
    auth = build_auth_response(db, user)
    set_auth_cookie(response, auth.token)
    logger.info("auth.login", extra={"user_id": user.id})
    return auth


@router.post("/logout", status_code=204, summary="Se déconnecter")
def logout(response: Response) -> None:
    response.delete_cookie(settings.cookie_name, path="/")


@router.get("/me", response_model=UserOut, summary="Profil courant")
def me(user: CurrentUser, db: DbDep) -> UserOut:
    return build_user_out(db, user)


@router.put(
    "/interests",
    response_model=UserOut,
    summary="Enregistrer les centres d'intérêt (onboarding)",
)
def update_interests(payload: InterestsRequest, user: CurrentUser, db: DbDep) -> UserOut:
    found = set(db.scalars(select(Category.id).where(Category.id.in_(payload.category_ids))).all())
    missing = sorted(set(payload.category_ids) - found)
    if missing:
        raise api_error(
            404,
            "category_not_found",
            "Catégorie introuvable.",
            {"category_ids": missing},
        )

    db.execute(delete(UserInterest).where(UserInterest.user_id == user.id))
    db.add_all(
        UserInterest(user_id=user.id, category_id=category_id)
        for category_id in payload.category_ids
    )
    if user.onboarded_at is None:
        user.onboarded_at = datetime.now(UTC)
    db.flush()
    invalidate_user(db, user.id)
    logger.info("auth.interests.updated", extra={"user_id": user.id})
    return build_user_out(db, user)
