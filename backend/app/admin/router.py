"""Endpoints d'administration : statistiques, comparaison, ré-entraînement."""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth.dependencies import AdminUser, DbDep
from app.auth.models import User
from app.catalog.models import Category, Course, Lesson
from app.catalog.service import escape_like
from app.core.errors import api_error
from app.learning.models import (
    Enrollment,
    Interaction,
    LessonCompletion,
    Rating,
    TrainingRun,
)
from app.recommendations.schemas import RecommendedCourse
from app.recommendations.service import hydrate_entries, seen_course_ids
from app.recommendations.store import ModelUnavailable, get_model_store
from app.recommendations.training import create_training_run, execute_training
from app.recsys.algorithms.hybrid import HybridRecommender
from app.recsys.registry import (
    ALGORITHM_BY_NAME,
    ALGORITHM_NAMES,
    ALGORITHM_SOURCES,
    algorithm_catalog,
    algorithm_source,
)

router = APIRouter(prefix="/admin", tags=["administration"])


class AdminOverview(BaseModel):
    users: int
    learners: int
    admins: int
    onboarded_users: int
    cold_users: int
    categories: int
    courses: int
    lessons: int
    enrollments: int
    completions: int
    ratings: int
    interactions: int


def _count(db: Session, model: Any) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


@router.get("/overview", response_model=AdminOverview, summary="Vue d'ensemble")
def overview(_: AdminUser, db: DbDep) -> AdminOverview:
    cold_users = (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(~select(Interaction.id).where(Interaction.user_id == User.id).exists())
        )
        or 0
    )
    return AdminOverview(
        users=_count(db, User),
        learners=db.scalar(select(func.count()).select_from(User).where(User.role == "learner"))
        or 0,
        admins=db.scalar(select(func.count()).select_from(User).where(User.role == "admin")) or 0,
        onboarded_users=db.scalar(
            select(func.count()).select_from(User).where(User.onboarded_at.is_not(None))
        )
        or 0,
        cold_users=cold_users,
        categories=_count(db, Category),
        courses=_count(db, Course),
        lessons=_count(db, Lesson),
        enrollments=_count(db, Enrollment),
        completions=_count(db, LessonCompletion),
        ratings=_count(db, Rating),
        interactions=_count(db, Interaction),
    )


class TrainingRunOut(BaseModel):
    id: int
    kind: str
    status: str
    params: dict[str, Any]
    metrics: dict[str, Any] | None
    artifact_path: str | None
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    model_version: str


class AlgorithmsResponse(BaseModel):
    algorithms: list[dict[str, object]]
    hybrid_weights: dict[str, float]
    active_model_version: str | None


class RetrainAccepted(BaseModel):
    run_id: int
    status: str
    model_version: str


def _run_out(run: TrainingRun) -> TrainingRunOut:
    return TrainingRunOut(
        id=run.id,
        kind=run.kind,
        status=run.status,
        params=run.params or {},
        metrics=run.metrics,
        artifact_path=run.artifact_path,
        error=run.error,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_at=run.created_at,
        model_version=f"r{run.id}",
    )


@router.get(
    "/algorithms",
    response_model=AlgorithmsResponse,
    summary="Algorithmes disponibles et version active",
)
def algorithms(_: AdminUser, db: DbDep) -> AlgorithmsResponse:
    from app.core.config import get_settings

    settings = get_settings()
    return AlgorithmsResponse(
        algorithms=algorithm_catalog(),
        hybrid_weights=dict(settings.hybrid_weights),
        active_model_version=get_model_store().latest_version(db),
    )


@router.post(
    "/models/retrain",
    response_model=RetrainAccepted,
    status_code=202,
    summary="Déclencher un réentraînement asynchrone",
)
def retrain(_: AdminUser, db: DbDep, background: BackgroundTasks) -> RetrainAccepted:
    running = db.scalar(
        select(TrainingRun.id)
        .where(TrainingRun.kind == "train", TrainingRun.status.in_(("queued", "running")))
        .limit(1)
    )
    if running is not None:
        raise api_error(
            409,
            "training_in_progress",
            "Un entraînement est déjà en cours.",
            {"run_id": int(running)},
        )
    run = create_training_run(db)
    db.commit()
    db.refresh(run)
    background.add_task(execute_training, run.id)
    return RetrainAccepted(run_id=run.id, status=run.status, model_version=f"r{run.id}")


@router.get(
    "/training-runs",
    response_model=list[TrainingRunOut],
    summary="Historique des entraînements",
)
def training_runs(
    _: AdminUser,
    db: DbDep,
    limit: int = Query(default=12, ge=1, le=50),
) -> list[TrainingRunOut]:
    runs = db.scalars(
        select(TrainingRun)
        .where(TrainingRun.kind == "train")
        .order_by(TrainingRun.id.desc())
        .limit(limit)
    ).all()
    return [_run_out(run) for run in runs]


@router.get(
    "/training-runs/{run_id}",
    response_model=TrainingRunOut,
    summary="Statut d'un entraînement",
)
def training_run(run_id: int, _: AdminUser, db: DbDep) -> TrainingRunOut:
    run = db.get(TrainingRun, run_id)
    if run is None:
        raise api_error(404, "run_not_found", "Run d'entraînement introuvable.")
    return _run_out(run)


@router.get(
    "/evaluation",
    summary="Derniers résultats d'évaluation hors ligne (artefact réel)",
)
def evaluation(_: AdminUser) -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "evaluation_results" / "evaluation.json"
    if not path.exists():
        raise api_error(
            404,
            "evaluation_not_found",
            "Aucun rapport d'évaluation trouvé. Exécutez scripts/evaluate.py.",
        )
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


class AdminUserOut(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    onboarded: bool
    interactions: int


@router.get(
    "/users",
    response_model=list[AdminUserOut],
    summary="Rechercher des apprenants pour le laboratoire",
)
def users(
    _: AdminUser,
    db: DbDep,
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=12, ge=1, le=50),
) -> list[AdminUserOut]:
    interaction_count = func.count(Interaction.id).label("interactions")
    statement = (
        select(
            User.id,
            User.full_name,
            User.email,
            User.role,
            User.onboarded_at,
            interaction_count,
        )
        .outerjoin(Interaction, Interaction.user_id == User.id)
        .group_by(User.id)
        .order_by(User.id)
        .limit(limit)
    )
    if q.strip():
        pattern = f"%{escape_like(q.strip())}%"
        statement = statement.where(
            or_(
                User.full_name.ilike(pattern, escape="\\"),
                User.email.ilike(pattern, escape="\\"),
            )
        )
    return [
        AdminUserOut(
            id=int(row.id),
            full_name=str(row.full_name),
            email=str(row.email),
            role=str(row.role),
            onboarded=row.onboarded_at is not None,
            interactions=int(row.interactions),
        )
        for row in db.execute(statement).all()
    ]


class AlgorithmSourceOut(BaseModel):
    name: str
    module: str
    source: str


@router.get(
    "/algorithms/{algo}/source",
    response_model=AlgorithmSourceOut,
    summary="Code source en lecture seule d'un algorithme",
)
def algorithm_code(algo: str, _: AdminUser) -> AlgorithmSourceOut:
    info = ALGORITHM_BY_NAME.get(algo)
    if info is None:
        raise api_error(404, "unknown_algorithm", "Algorithme inconnu.", {"algo": algo})
    module = ALGORITHM_SOURCES[algo].__name__
    try:
        source = algorithm_source(algo)
    except (KeyError, OSError) as exc:
        raise api_error(
            404, "source_unavailable", "Le code source de cet algorithme est indisponible."
        ) from exc
    return AlgorithmSourceOut(name=algo, module=module, source=source)


class AlgorithmTestRequest(BaseModel):
    user_id: int | None = Field(
        default=None, description="Apprenant à tester ; par défaut, l'administrateur connecté."
    )
    limit: int = Field(default=10, ge=1, le=30)
    hybrid_weights: dict[str, float] | None = Field(
        default=None,
        description="Poids personnalisés pour l'hybride ; ignorés pour les autres algorithmes.",
    )


class AlgorithmTestResponse(BaseModel):
    algo: str
    label: str
    model_version: str
    user_id: int
    personalized: bool
    duration_ms: float
    weights: dict[str, float] | None
    items: list[RecommendedCourse]


@router.post(
    "/algorithms/{algo}/test",
    response_model=AlgorithmTestResponse,
    summary="Tester un algorithme sur un apprenant (sans cache)",
)
def test_algorithm(
    algo: str,
    payload: AlgorithmTestRequest,
    admin: AdminUser,
    db: DbDep,
) -> AlgorithmTestResponse:
    info = ALGORITHM_BY_NAME.get(algo)
    if info is None:
        raise api_error(
            404,
            "unknown_algorithm",
            "Algorithme inconnu.",
            {"algo": algo, "available": list(ALGORITHM_NAMES)},
        )
    user_id = payload.user_id if payload.user_id is not None else admin.id
    target = db.get(User, user_id)
    if target is None:
        raise api_error(404, "user_not_found", "Apprenant introuvable.", {"user_id": user_id})
    if payload.hybrid_weights is not None and algo != "hybrid":
        raise api_error(
            422,
            "weights_not_supported",
            "Les poids personnalisés ne concernent que l'algorithme hybride.",
        )

    store = get_model_store()
    try:
        bundle = store.bundle_for(db)
    except ModelUnavailable as exc:
        raise api_error(
            503,
            "model_unavailable",
            "Aucun modèle entraîné n'est disponible.",
        ) from exc

    try:
        model = bundle.models[algo]
    except KeyError as exc:
        raise api_error(
            503,
            "model_unavailable",
            "L'artefact de modèle actif ne contient pas cet algorithme.",
            {"algo": algo, "model_version": bundle.model_version},
        ) from exc
    if algo == "hybrid" and payload.hybrid_weights is not None:
        try:
            model = HybridRecommender(
                components={
                    name: bundle.models[name]
                    for name in ("content", "tfidf", "embeddings", "item_cf", "svd")
                },
                weights=payload.hybrid_weights,
            ).fit(bundle.dataset)
        except (ValueError, KeyError) as exc:
            raise api_error(
                422,
                "invalid_weights",
                "Poids de l'hybride invalides : ils doivent couvrir les cinq composants et sommer à 1.",
                {"error": str(exc)},
            ) from exc

    started = time.perf_counter()
    recommendations = model.recommend(
        user_id,
        k=payload.limit,
        exclude=seen_course_ids(db, user_id),
    )
    duration_ms = round((time.perf_counter() - started) * 1_000, 2)
    entries = [
        {
            "course_id": recommendation.item_id,
            "score": recommendation.score,
            "reason_code": recommendation.reason_code,
            "reason": recommendation.reason,
        }
        for recommendation in recommendations
    ]
    return AlgorithmTestResponse(
        algo=algo,
        label=info.label,
        model_version=bundle.model_version,
        user_id=user_id,
        personalized=bundle.dataset.has_interactions(user_id),
        duration_ms=duration_ms,
        weights=dict(model.weights) if isinstance(model, HybridRecommender) else None,
        items=hydrate_entries(db, entries, algo, bundle.model_version),
    )
