"""Artefact de modèle : dataset + six modèles ajustés + métadonnées."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.recsys.base import Recommender
from app.recsys.dataset import Dataset


@dataclass(frozen=True, slots=True)
class ModelBundle:
    """Tout ce qui est nécessaire pour servir des recommandations sans réentraîner."""

    model_version: str
    dataset: Dataset
    models: dict[str, Recommender]
    params: dict[str, Any]
    metrics: dict[str, Any]
    trained_at: str
