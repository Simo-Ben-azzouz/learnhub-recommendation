"""Service de recommandation : cache, exclusions, hydratation et raisons."""

from __future__ import annotations

import logging
import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auth.models import User
from app.catalog.models import Course
from app.catalog.service import course_summary
from app.core.errors import api_error
from app.learning.models import Enrollment, Interaction
from app.recommendations.cache import get_cached, put_cached
from app.recommendations.schemas import (
    RecommendationResponse,
    RecommendedCourse,
    SimilarResponse,
)
from app.recommendations.store import ModelUnavailable, get_model_store
from app.recsys import reasons
from app.recsys.registry import ALGORITHM_NAMES

logger = logging.getLogger("learnhub.recsys")


def recommend_for_user(
    session: Session,
    user: User,
    *,
    algo: str,
    limit: int,
    context: str = "home",
) -> RecommendationResponse:
    """Retourne des recommandations personnalisées, servies depuis le cache si possible."""
    if algo not in ALGORITHM_NAMES:
        raise api_error(
            422,
            "unknown_algorithm",
            "Algorithme de recommandation inconnu.",
            {"algo": algo, "available": list(ALGORITHM_NAMES)},
        )

    started = time.perf_counter()
    store = get_model_store()
    try:
        model_version = store.latest_version(session)
        if model_version is None:
            raise ModelUnavailable("aucun modèle entraîné")
        cached = get_cached(
            session,
            user_id=user.id,
            algo=algo,
            context=context,
            model_version=model_version,
        )
        if cached is not None:
            response = RecommendationResponse(
                algo=algo,
                model_version=model_version,
                cached=True,
                items=hydrate_entries(session, cached, algo, model_version),
            )
            _log_request(user.id, algo, model_version, started, response.items, True)
            return response

        bundle = store.load(model_version)
        try:
            model = bundle.models[algo]
        except KeyError as exc:
            raise ModelUnavailable(
                f"algorithme {algo} absent de l'artefact {model_version}"
            ) from exc
        excluded = seen_course_ids(session, user.id)
        recommendations = model.recommend(user.id, k=limit, exclude=excluded)
        entries = [
            {
                "course_id": recommendation.item_id,
                "score": recommendation.score,
                "reason_code": recommendation.reason_code,
                "reason": recommendation.reason,
            }
            for recommendation in recommendations
        ]
        put_cached(
            session,
            user_id=user.id,
            algo=algo,
            context=context,
            model_version=model_version,
            items=entries,
        )
        response = RecommendationResponse(
            algo=algo,
            model_version=model_version,
            cached=False,
            items=hydrate_entries(session, entries, algo, model_version),
        )
        _log_request(user.id, algo, model_version, started, response.items, False)
        return response
    except ModelUnavailable as exc:
        logger.warning("rec.model.unavailable", extra={"algo": algo})
        raise api_error(
            503,
            "model_unavailable",
            "Le moteur de recommandation n'est pas encore entraîné. Réessayez plus tard.",
        ) from exc


def similar_for_course(
    session: Session,
    course: Course,
    *,
    algo: str,
    limit: int,
) -> SimilarResponse:
    """Retourne des cours proches d'un cours donné (non mis en cache)."""
    if algo not in ALGORITHM_NAMES:
        raise api_error(
            422,
            "unknown_algorithm",
            "Algorithme de recommandation inconnu.",
            {"algo": algo, "available": list(ALGORITHM_NAMES)},
        )

    store = get_model_store()
    try:
        model_version = store.latest_version(session)
        if model_version is None:
            raise ModelUnavailable("aucun modèle entraîné")
        bundle = store.load(model_version)
        try:
            model = bundle.models[algo]
        except KeyError as exc:
            raise ModelUnavailable(
                f"algorithme {algo} absent de l'artefact {model_version}"
            ) from exc
        code, text = reasons.similar_to_course(course.title)
        entries = [
            {
                "course_id": item.item_id,
                "score": item.score,
                "reason_code": code,
                "reason": text,
            }
            for item in model.similar_items(course.id, k=limit)
        ]
        return SimilarResponse(
            algo=algo,
            model_version=model_version,
            cached=False,
            items=hydrate_entries(session, entries, algo, model_version),
        )
    except ModelUnavailable as exc:
        logger.warning("rec.model.unavailable", extra={"algo": algo})
        raise api_error(
            503,
            "model_unavailable",
            "Le moteur de recommandation n'est pas encore entraîné. Réessayez plus tard.",
        ) from exc


def seen_course_ids(session: Session, user_id: int) -> set[int]:
    """Cours déjà vus ou suivis, lus en base pour rester à jour après l'entraînement."""
    seen = set(
        session.scalars(select(Interaction.course_id).where(Interaction.user_id == user_id)).all()
    )
    seen.update(
        session.scalars(select(Enrollment.course_id).where(Enrollment.user_id == user_id)).all()
    )
    return {int(course_id) for course_id in seen}


def hydrate_entries(
    session: Session,
    entries: list[dict[str, Any]],
    algo: str,
    model_version: str,
) -> list[RecommendedCourse]:
    """Reconstruit les fiches cours à partir des identifiants stockés."""
    course_ids = [int(entry["course_id"]) for entry in entries]
    if not course_ids:
        return []
    courses = {
        course.id: course
        for course in session.scalars(
            select(Course).options(joinedload(Course.category)).where(Course.id.in_(course_ids))
        ).all()
    }
    hydrated: list[RecommendedCourse] = []
    for entry in entries:
        course = courses.get(int(entry["course_id"]))
        if course is None:
            continue
        hydrated.append(
            RecommendedCourse(
                course=course_summary(course),
                score=float(entry["score"]),
                reason_code=str(entry["reason_code"]),
                reason=str(entry["reason"]),
                source_algo=algo,
                model_version=model_version,
            )
        )
    return hydrated


def _log_request(
    user_id: int,
    algo: str,
    model_version: str,
    started: float,
    items: list[RecommendedCourse],
    cached: bool,
) -> None:
    logger.info(
        "rec.request",
        extra={
            "user_id": user_id,
            "algo": algo,
            "model_version": model_version,
            "duration_ms": round((time.perf_counter() - started) * 1_000, 2),
            "n_items": len(items),
            "cache": "hit" if cached else "miss",
        },
    )
