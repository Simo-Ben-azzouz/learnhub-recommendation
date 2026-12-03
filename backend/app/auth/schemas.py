from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.catalog.schemas import CategoryBrief

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


def normalize_email(value: str) -> str:
    return value.strip().lower()


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        normalized = normalize_email(value)
        if not EMAIL_PATTERN.match(normalized):
            raise ValueError("adresse e-mail invalide")
        return normalized

    @field_validator("password")
    @classmethod
    def _strong_password(cls, value: str) -> str:
        if not any(char.isalpha() for char in value) or not any(char.isdigit() for char in value):
            raise ValueError("le mot de passe doit contenir au moins une lettre et un chiffre")
        return value

    @field_validator("full_name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("nom complet invalide")
        return normalized


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _normalize(cls, value: str) -> str:
        return normalize_email(value)


class InterestsRequest(BaseModel):
    category_ids: list[int] = Field(min_length=1, max_length=5)

    @field_validator("category_ids")
    @classmethod
    def _unique(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise ValueError("les catégories doivent être distinctes")
        return value


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    onboarded_at: datetime | None
    created_at: datetime
    interests: list[CategoryBrief]


class AuthResponse(BaseModel):
    user: UserOut
    token: str
    token_type: str = "bearer"
