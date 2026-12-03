"""Registre des six algorithmes exposés par l'API."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from app.recsys.algorithms.content import ContentBasedRecommender
from app.recsys.algorithms.hybrid import COMPONENT_NAMES, HybridRecommender
from app.recsys.algorithms.item_cf import ItemCFRecommender
from app.recsys.algorithms.matrix_factorization import MatrixFactorizationRecommender
from app.recsys.algorithms.popularity import PopularityRecommender
from app.recsys.algorithms.user_cf import UserCFRecommender
from app.recsys.base import Recommender
from app.recsys.dataset import Dataset


@dataclass(frozen=True, slots=True)
class AlgorithmInfo:
    """Métadonnées d'un algorithme, exposées à l'administration et au frontend."""

    name: str
    label: str
    description: str
    family: str
    requires_ratings: bool


ALGORITHM_INFO: tuple[AlgorithmInfo, ...] = (
    AlgorithmInfo(
        name="popularity",
        label=PopularityRecommender.label,
        description=PopularityRecommender.description,
        family="baseline",
        requires_ratings=False,
    ),
    AlgorithmInfo(
        name="content",
        label=ContentBasedRecommender.label,
        description=ContentBasedRecommender.description,
        family="content",
        requires_ratings=False,
    ),
    AlgorithmInfo(
        name="item_cf",
        label=ItemCFRecommender.label,
        description=ItemCFRecommender.description,
        family="collaboratif",
        requires_ratings=False,
    ),
    AlgorithmInfo(
        name="user_cf",
        label=UserCFRecommender.label,
        description=UserCFRecommender.description,
        family="collaboratif",
        requires_ratings=False,
    ),
    AlgorithmInfo(
        name="mf",
        label=MatrixFactorizationRecommender.label,
        description=MatrixFactorizationRecommender.description,
        family="latent",
        requires_ratings=True,
    ),
    AlgorithmInfo(
        name="hybrid",
        label=HybridRecommender.label,
        description=HybridRecommender.description,
        family="hybride",
        requires_ratings=False,
    ),
)

ALGORITHM_NAMES: tuple[str, ...] = tuple(info.name for info in ALGORITHM_INFO)
ALGORITHM_BY_NAME: dict[str, AlgorithmInfo] = {info.name: info for info in ALGORITHM_INFO}


def algorithm_catalog() -> list[dict[str, object]]:
    """Retourne les métadonnées sérialisables des six algorithmes."""
    return [asdict(info) for info in ALGORITHM_INFO]


def fit_models(
    dataset: Dataset,
    *,
    hybrid_weights: dict[str, float],
    seed: int = 42,
) -> dict[str, Recommender]:
    """Entraîne les six modèles et retourne le registre nom → modèle ajusté."""
    components: dict[str, Recommender] = {
        "content": ContentBasedRecommender(),
        "item_cf": ItemCFRecommender(),
        "user_cf": UserCFRecommender(),
        "mf": MatrixFactorizationRecommender(seed=seed),
    }
    for component in components.values():
        component.fit(dataset)

    models: dict[str, Recommender] = {
        "popularity": PopularityRecommender().fit(dataset),
        **components,
    }
    if set(components) != set(COMPONENT_NAMES):
        raise RuntimeError("le registre des composants hybrides est incohérent")

    hybrid = HybridRecommender(components=components, weights=hybrid_weights)
    hybrid.fit(dataset)
    models["hybrid"] = hybrid
    return models
