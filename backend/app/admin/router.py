"""Endpoints d'administration : statistiques, comparaison, ré-entraînement."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import AdminUser, DbDep
from app.auth.models import User
from app.catalog.models import Category, Course, Lesson
from app.core.errors import api_error
from app.learning.models import (
    Enrollment,
    Interaction,
    LessonCompletion,
    Rating,
    TrainingRun,
)
from app.recommendations.store import get_model_store
from app.recommendations.training import create_training_run, execute_training
from app.recsys.registry import algorithm_catalog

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
