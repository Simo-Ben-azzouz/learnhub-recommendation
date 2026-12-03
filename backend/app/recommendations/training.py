"""Orchestration de l'entraînement : runs, artefacts versionnés, purge du cache."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import session_scope
from app.learning.models import TrainingRun
from app.recommendations.cache import invalidate_all
from app.recommendations.dataset import build_dataset
from app.recommendations.store import get_model_store
from app.recsys.bundle import ModelBundle
from app.recsys.dataset import Dataset
from app.recsys.registry import ALGORITHM_NAMES, fit_models

logger = logging.getLogger("learnhub.recsys")
ARTIFACTS_TO_KEEP = 3


def default_params() -> dict[str, Any]:
    settings = get_settings()
    return {
        "algorithms": list(ALGORITHM_NAMES),
        "seed": settings.seed,
        "hybrid_weights": dict(settings.hybrid_weights),
    }


def create_training_run(
    session: Session,
    *,
    kind: str = "train",
    params: dict[str, Any] | None = None,
) -> TrainingRun:
    """Crée une ligne ``training_runs`` en statut ``queued`` (à committer par l'appelant)."""
    run = TrainingRun(
        kind=kind,
        status="queued",
        params=params or default_params(),
    )
    session.add(run)
    session.flush()
    return run


def execute_training(run_id: int) -> bool:
    """Exécute un run : lit le dataset, ajuste les 6 modèles et la baseline, sauvegarde, purge le cache.

    Retourne ``True`` en cas de succès. Toute exception est journalisée et le run
    passe en ``failed`` ; la fonction ne propage pas afin de rester sûre dans une
    ``BackgroundTasks`` FastAPI.
    """
    settings = get_settings()
    with session_scope() as session:
        run = session.get(TrainingRun, run_id)
        if run is None:
            raise ValueError(f"run d'entraînement {run_id} introuvable")
        run.status = "running"
        run.started_at = datetime.now(UTC)
        params = dict(run.params or {})

    try:
        with session_scope() as session:
            dataset = build_dataset(session)
        logger.info(
            "model.train.start",
            extra={
                "run_id": run_id,
                "n_users": int(dataset.user_ids.size),
                "n_items": int(dataset.item_ids.size),
                "n_interactions": int(dataset.interactions.nnz),
            },
        )

        models = fit_models(
            dataset,
            hybrid_weights=settings.hybrid_weights,
            seed=int(params.get("seed", settings.seed)),
        )
        metrics = _metrics(dataset, models)
        model_version = f"r{run_id}"
        bundle = ModelBundle(
            model_version=model_version,
            dataset=dataset,
            models=models,
            params=params,
            metrics=metrics,
            trained_at=datetime.now(UTC).isoformat(),
        )
        path = get_model_store().save(bundle)

        with session_scope() as session:
            run = session.get(TrainingRun, run_id)
            if run is None:
                raise ValueError(f"run d'entraînement {run_id} introuvable")
            run.status = "succeeded"
            run.metrics = metrics
            run.artifact_path = str(path)
            run.finished_at = datetime.now(UTC)
            invalidate_all(session)
        _prune_artifacts(settings.artifacts_dir)
        logger.info(
            "model.train.end",
            extra={
                "run_id": run_id,
                "model_version": model_version,
                "n_items": int(dataset.item_ids.size),
            },
        )
        return True
    except Exception as exc:
        logger.exception("model.train.failed", extra={"run_id": run_id})
        with session_scope() as session:
            run = session.get(TrainingRun, run_id)
            if run is not None:
                run.status = "failed"
                run.error = f"{type(exc).__name__}: {exc}"[:2_000]
                run.finished_at = datetime.now(UTC)
        return False


def _metrics(dataset: Dataset, models: dict[str, Any]) -> dict[str, Any]:
    factorization = models.get("svd")
    train_rmse = float(getattr(factorization, "train_rmse", 0.0))
    return {
        "n_users": int(dataset.user_ids.size),
        "n_users_with_history": int(dataset.has_history.sum()),
        "n_items": int(dataset.item_ids.size),
        "n_interactions": int(dataset.interactions.nnz),
        "n_ratings": int(dataset.ratings.nnz),
        "rating_rmse": round(train_rmse, 4),
        "dataset_fingerprint": dataset.fingerprint,
    }


def _prune_artifacts(directory: Path) -> None:
    """Conserve les ``ARTIFACTS_TO_KEEP`` artefacts les plus récents."""
    if not directory.exists():
        return
    artifacts: list[tuple[int, Path]] = []
    for path in directory.glob("r*.joblib"):
        suffix = path.stem[1:]
        if suffix.isdigit():
            artifacts.append((int(suffix), path))
    artifacts.sort(key=lambda item: item[0], reverse=True)
    for _, path in artifacts[ARTIFACTS_TO_KEEP:]:
        path.unlink(missing_ok=True)


def latest_run(session: Session) -> TrainingRun | None:
    """Dernier run d'entraînement, quel que soit son statut."""
    return session.scalar(
        select(TrainingRun)
        .where(TrainingRun.kind == "train")
        .order_by(TrainingRun.id.desc())
        .limit(1)
    )
