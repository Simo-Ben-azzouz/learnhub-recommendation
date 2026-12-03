"""Chargement et sauvegarde des artefacts de modèle (joblib) côté adaptateur."""

from __future__ import annotations

import logging
import threading
from functools import lru_cache
from pathlib import Path

import joblib
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.learning.models import TrainingRun
from app.recsys.bundle import ModelBundle

logger = logging.getLogger("learnhub.recsys")


class ModelUnavailable(RuntimeError):
    """Aucun artefact entraîné n'est disponible pour servir une recommandation."""


class ModelStore:
    """Accès disque aux bundles ``r{run_id}.joblib`` avec cache mémoire par mtime."""

    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)
        self._bundles: dict[str, tuple[float, ModelBundle]] = {}
        self._lock = threading.Lock()

    def path_for(self, model_version: str) -> Path:
        return self.directory / f"{model_version}.joblib"

    def save(self, bundle: ModelBundle) -> Path:
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.path_for(bundle.model_version)
        joblib.dump(bundle, path, compress=3)
        with self._lock:
            self._bundles.pop(bundle.model_version, None)
        logger.info(
            "model.saved",
            extra={"model_version": bundle.model_version, "path": str(path)},
        )
        return path

    def load(self, model_version: str) -> ModelBundle:
        path = self.path_for(model_version)
        if not path.exists():
            raise ModelUnavailable(f"artefact introuvable pour la version {model_version}")
        modified = path.stat().st_mtime
        with self._lock:
            cached = self._bundles.get(model_version)
        if cached is not None and cached[0] == modified:
            return cached[1]

        bundle = joblib.load(path)
        if not isinstance(bundle, ModelBundle):
            raise ModelUnavailable(f"l'artefact {path} n'est pas un bundle de modèle valide")
        with self._lock:
            self._bundles[model_version] = (modified, bundle)
        logger.info("model.loaded", extra={"model_version": model_version})
        return bundle

    def latest_version(self, session: Session) -> str | None:
        run_id = session.scalar(
            select(TrainingRun.id)
            .where(TrainingRun.kind == "train", TrainingRun.status == "succeeded")
            .order_by(TrainingRun.id.desc())
            .limit(1)
        )
        return f"r{int(run_id)}" if run_id is not None else None

    def bundle_for(self, session: Session, model_version: str | None = None) -> ModelBundle:
        version = model_version or self.latest_version(session)
        if version is None:
            raise ModelUnavailable("aucun modèle entraîné n'est disponible")
        return self.load(version)

    def clear_memory(self) -> None:
        with self._lock:
            self._bundles.clear()


@lru_cache
def get_model_store() -> ModelStore:
    return ModelStore(get_settings().artifacts_dir)
