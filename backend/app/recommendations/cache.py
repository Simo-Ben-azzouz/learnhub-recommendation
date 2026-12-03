"""Cache de recommandations en PostgreSQL (TTL + invalidation ciblée)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.learning.models import RecommendationCache


def get_cached(
    session: Session,
    *,
    user_id: int,
    algo: str,
    context: str,
    model_version: str,
    now: datetime | None = None,
) -> list[dict[str, Any]] | None:
    """Retourne les entrées en cache si elles existent et ne sont pas expirées."""
    moment = now or datetime.now(UTC)
    payload = session.scalar(
        select(RecommendationCache.payload)
        .where(
            RecommendationCache.user_id == user_id,
            RecommendationCache.algo == algo,
            RecommendationCache.context == context,
            RecommendationCache.model_version == model_version,
            RecommendationCache.expires_at > moment,
        )
        .limit(1)
    )
    if payload is None:
        return None
    items = payload.get("items") if isinstance(payload, dict) else None
    return list(items) if isinstance(items, list) else None


def put_cached(
    session: Session,
    *,
    user_id: int,
    algo: str,
    context: str,
    model_version: str,
    items: list[dict[str, Any]],
    now: datetime | None = None,
) -> None:
    """Écrit ou rafraîchit une entrée de cache (clé unique user/algo/contexte/version)."""
    moment = now or datetime.now(UTC)
    expires_at = moment + timedelta(seconds=get_settings().cache_ttl_seconds)
    statement = (
        pg_insert(RecommendationCache)
        .values(
            user_id=user_id,
            algo=algo,
            context=context,
            model_version=model_version,
            payload={"items": items},
            created_at=moment,
            expires_at=expires_at,
        )
        .on_conflict_do_update(
            index_elements=["user_id", "algo", "context", "model_version"],
            set_={
                "payload": {"items": items},
                "created_at": moment,
                "expires_at": expires_at,
            },
        )
    )
    session.execute(statement)


def invalidate_user(session: Session, user_id: int) -> None:
    """Purge toutes les recommandations d'un utilisateur (après une interaction)."""
    session.execute(delete(RecommendationCache).where(RecommendationCache.user_id == user_id))


def invalidate_all(session: Session) -> None:
    """Purge le cache complet (après un réentraînement)."""
    session.execute(delete(RecommendationCache))
