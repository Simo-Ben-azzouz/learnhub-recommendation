from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import User, UserInterest
from app.auth.schemas import AuthResponse, UserOut, normalize_email
from app.catalog.models import Category
from app.catalog.schemas import CategoryBrief
from app.core.config import get_settings
from app.core.errors import api_error
from app.core.security import hash_password, verify_password

settings = get_settings()


def issue_token(user: User) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user.id),
        "role": user.role,
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expires_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        return None
    return payload if isinstance(payload.get("sub"), str) else None


def set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=settings.jwt_expires_minutes * 60,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def create_user(session: Session, *, email: str, password: str, full_name: str) -> User:
    normalized = normalize_email(email)
    if session.scalar(select(User.id).where(User.email == normalized)) is not None:
        raise api_error(409, "email_taken", "Un compte existe déjà avec cette adresse.")
    user = User(
        email=normalized,
        password_hash=hash_password(password),
        full_name=full_name,
        role="learner",
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError:
        raise api_error(409, "email_taken", "Un compte existe déjà avec cette adresse.") from None
    return user


def authenticate(session: Session, email: str, password: str) -> User | None:
    user = session.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


def build_user_out(session: Session, user: User) -> UserOut:
    categories = session.scalars(
        select(Category)
        .join(UserInterest, UserInterest.category_id == Category.id)
        .where(UserInterest.user_id == user.id)
        .order_by(Category.name)
    ).all()
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        onboarded_at=user.onboarded_at,
        created_at=user.created_at,
        interests=[CategoryBrief.model_validate(category) for category in categories],
    )


def build_auth_response(session: Session, user: User) -> AuthResponse:
    return AuthResponse(user=build_user_out(session, user), token=issue_token(user))
