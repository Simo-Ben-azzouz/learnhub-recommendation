from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

HYBRID_ALGORITHMS = frozenset({"content", "tfidf", "embeddings", "item_cf", "svd"})


class Settings(BaseSettings):
    """Configuration applicative, lue depuis l'environnement (et `.env` en développement)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "LearnHub API"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://learnhub:learnhub@localhost:5432/learnhub"

    jwt_secret: str = "dev-only-change-this-secret-before-any-deployment-0123456789"
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = 60 * 24 * 7
    cookie_name: str = "learnhub_token"
    cookie_secure: bool = False
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    cache_ttl_seconds: int = 600
    # Chemin stable quel que soit le répertoire courant (Docker, Vercel, tests).
    artifacts_dir: Path = Path(__file__).resolve().parents[2] / "artifacts"
    hybrid_weights: dict[str, float] = {
        "content": 0.15,
        "tfidf": 0.15,
        "embeddings": 0.15,
        "item_cf": 0.30,
        "svd": 0.25,
    }

    seed: int = 42
    seed_anchor: date | None = None

    @field_validator("seed_anchor", mode="before")
    @classmethod
    def _empty_anchor_is_none(cls, value: Any) -> Any:
        if value == "" or value is None:
            return None
        return value

    @field_validator("log_level")
    @classmethod
    def _valid_log_level(cls, value: str) -> str:
        level = value.upper()
        if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"niveau de log invalide : {value}")
        return level

    @model_validator(mode="after")
    def _validate_hybrid_weights(self) -> Settings:
        keys = set(self.hybrid_weights)
        if keys != HYBRID_ALGORITHMS:
            raise ValueError(
                f"HYBRID_WEIGHTS doit contenir exactement {sorted(HYBRID_ALGORITHMS)}, reçu {sorted(keys)}"
            )
        if any(weight < 0 for weight in self.hybrid_weights.values()):
            raise ValueError("HYBRID_WEIGHTS ne peut pas contenir de poids négatif")
        total = sum(self.hybrid_weights.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"HYBRID_WEIGHTS doit sommer à 1.0, reçu {total}")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
