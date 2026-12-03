from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.service import decode_token
from app.core.config import get_settings
from app.core.errors import api_error
from app.db.session import get_db

settings = get_settings()

DbDep = Annotated[Session, Depends(get_db)]


def _extract_token(request: Request) -> str | None:
    authorization = request.headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        if token:
            return token
    return request.cookies.get(settings.cookie_name)


def get_current_user(request: Request, db: DbDep) -> User:
    token = _extract_token(request)
    payload = decode_token(token) if token else None
    if payload is None:
        raise api_error(401, "unauthenticated", "Authentification requise.")

    try:
        user_id = int(payload["sub"])
    except KeyError, TypeError, ValueError:
        raise api_error(401, "unauthenticated", "Jeton invalide.") from None

    user = db.get(User, user_id)
    if user is None:
        raise api_error(401, "unauthenticated", "Compte introuvable.")
    return user


def get_optional_user(request: Request, db: DbDep) -> User | None:
    token = _extract_token(request)
    payload = decode_token(token) if token else None
    if payload is None:
        return None
    try:
        user_id = int(payload["sub"])
    except KeyError, TypeError, ValueError:
        return None
    return db.get(User, user_id)


def require_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != "admin":
        raise api_error(403, "forbidden", "Droits administrateur requis.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]
AdminUser = Annotated[User, Depends(require_admin)]
