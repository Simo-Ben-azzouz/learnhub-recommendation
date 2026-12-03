"""Contrat commun aux six algorithmes de recommandation.

Le contrat imposé est volontairement minimal :

* ``fit(dataset)`` entraîne le modèle (ou mémorise les matrices) ;
* ``recommend(user_id, k, exclude)`` retourne au plus ``k`` cours ordonnés ;
* ``similar_items(item_id, k)`` retourne des cours proches d'un cours donné.

La prédiction de note est une capacité séparée (``RatingPredictor``), portée par la
factorisation matricielle, afin de ne pas polluer le contrat de ranking.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Collection
from dataclasses import dataclass
from typing import ClassVar, Protocol, Self, runtime_checkable

import numpy as np
from numpy.typing import NDArray

from app.recsys import reasons
from app.recsys.dataset import Dataset

FloatArray = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Recommendation:
    """Un cours recommandé, avec son score et sa justification."""

    item_id: int
    score: float
    reason_code: str
    reason: str


@dataclass(frozen=True, slots=True)
class SimilarItem:
    """Un cours jugé proche d'un cours source."""

    item_id: int
    score: float


@runtime_checkable
class RatingPredictor(Protocol):
    """Capacité optionnelle : estimer la note qu'un utilisateur donnerait à un cours."""

    def predict_rating(self, user_id: int, item_id: int) -> float:
        """Retourne une note estimée dans l'intervalle [1, 5]."""
        ...


def scale_max(values: FloatArray) -> FloatArray:
    """Ramène les valeurs dans [0, 1] en divisant par le maximum (0 reste 0)."""
    maximum = float(np.max(values)) if values.size else 0.0
    if maximum <= 0.0:
        return np.zeros_like(values, dtype=np.float64)
    return np.asarray(values / maximum, dtype=np.float64)


def min_max(values: FloatArray) -> FloatArray:
    """Normalisation min-max ; un vecteur constant devient nul."""
    if not values.size:
        return values
    minimum = float(np.min(values))
    maximum = float(np.max(values))
    if maximum - minimum <= 1e-12:
        return np.zeros_like(values, dtype=np.float64)
    return np.asarray((values - minimum) / (maximum - minimum), dtype=np.float64)


def top_k(
    scores: FloatArray,
    item_ids: NDArray[np.int64],
    k: int,
    exclude: Collection[int],
) -> list[tuple[int, float]]:
    """Sélectionne les ``k`` meilleurs scores avec un tie-break par ``item_id`` croissant."""
    if k <= 0 or not scores.size:
        return []

    clean = np.nan_to_num(
        np.asarray(scores, dtype=np.float64), nan=-np.inf, posinf=np.inf, neginf=-np.inf
    )
    if exclude:
        excluded = np.fromiter(
            (int(item_id) in exclude for item_id in item_ids),
            dtype=bool,
            count=int(item_ids.size),
        )
        clean = np.where(excluded, -np.inf, clean)

    # np.lexsort : la dernière clé est la clé primaire. Ici -score puis item_id.
    order = np.lexsort((item_ids, -clean))
    results: list[tuple[int, float]] = []
    for index in order:
        score = float(clean[index])
        if score == -np.inf:
            continue
        results.append((int(item_ids[index]), score))
        if len(results) >= k:
            break
    return results


class Recommender(ABC):
    """Base commune : fallback de cold-start, exclusion, tie-break et raisons."""

    name: ClassVar[str]
    label: ClassVar[str]
    description: ClassVar[str]
    requires_ratings: ClassVar[bool] = False

    def __init__(self) -> None:
        self.dataset: Dataset | None = None
        self._popularity: FloatArray | None = None

    @property
    def fitted(self) -> bool:
        return self.dataset is not None

    @property
    def popularity(self) -> FloatArray:
        if self._popularity is None:
            raise RuntimeError("le modèle doit être entraîné avant utilisation")
        return self._popularity

    def fit(self, dataset: Dataset) -> Self:
        """Entraîne le modèle sur un instantané de données."""
        self.dataset = dataset
        self._popularity = self._compute_popularity(dataset)
        self._fit(dataset)
        return self

    def _compute_popularity(self, dataset: Dataset) -> FloatArray:
        raw = np.asarray(dataset.interactions.sum(axis=0)).ravel().astype(np.float64)
        return scale_max(raw)

    @abstractmethod
    def _fit(self, dataset: Dataset) -> None:
        """Entraînement spécifique à l'algorithme."""

    @abstractmethod
    def _raw_scores(self, user_id: int) -> FloatArray:
        """Scores bruts pour un utilisateur ayant un historique."""

    @abstractmethod
    def _similar_scores(self, item_id: int) -> FloatArray:
        """Scores de proximité bruts pour un cours connu du dataset."""

    def scores_for(self, user_id: int) -> FloatArray:
        """Scores pour tous les cours, cold-start inclus."""
        dataset = self._require_dataset()
        if not dataset.has_interactions(user_id):
            return self._cold_scores(user_id)
        return self._raw_scores(user_id)

    def similar_scores(self, item_id: int) -> FloatArray:
        """Scores de proximité, avec repli popularité pour un cours inconnu."""
        dataset = self._require_dataset()
        position = dataset.item_positions.get(item_id)
        if position is None:
            return self.popularity.copy()
        scores = self._similar_scores(item_id)
        if not np.any(scores > 0):
            return self._category_popularity(item_id)
        return scores

    def recommend(
        self,
        user_id: int,
        k: int = 10,
        exclude: Collection[int] | None = None,
    ) -> list[Recommendation]:
        """Recommande jusqu'à ``k`` cours non vus, avec une raison en français."""
        dataset = self._require_dataset()
        scores = self.scores_for(user_id)
        seen = set(dataset.seen_items.get(user_id, frozenset()))
        if exclude:
            seen.update(int(item_id) for item_id in exclude)

        recommendations: list[Recommendation] = []
        for item_id, score in top_k(scores, dataset.item_ids, k, seen):
            code, text = self._reason(user_id, item_id, score)
            recommendations.append(
                Recommendation(
                    item_id=item_id,
                    score=round(float(score), 6),
                    reason_code=code,
                    reason=text,
                )
            )
        return recommendations

    def similar_items(
        self,
        item_id: int,
        k: int = 10,
        exclude: Collection[int] | None = None,
    ) -> list[SimilarItem]:
        """Retourne les cours les plus proches du cours source."""
        dataset = self._require_dataset()
        scores = self.similar_scores(item_id)
        excluded = {item_id}
        if exclude:
            excluded.update(int(other) for other in exclude)
        return [
            SimilarItem(item_id=found_id, score=round(float(score), 6))
            for found_id, score in top_k(scores, dataset.item_ids, k, excluded)
        ]

    def _cold_scores(self, user_id: int) -> FloatArray:
        """Cold-start : popularité éventuellement boostée par les centres d'intérêt."""
        dataset = self._require_dataset()
        scores = self.popularity.copy()
        interests = dataset.user_interests.get(user_id, frozenset())
        if interests:
            mask = np.isin(dataset.item_categories, list(interests))
            if np.any(mask):
                scores = scores + 0.35 * mask.astype(np.float64)
                scores = scale_max(scores)
        return scores

    def _category_popularity(self, item_id: int) -> FloatArray:
        """Popularité restreinte à la catégorie du cours, avec repli global."""
        dataset = self._require_dataset()
        position = dataset.item_positions.get(item_id)
        if position is None:
            return self.popularity.copy()
        category = int(dataset.item_categories[position])
        mask = dataset.item_categories == category
        scores = np.where(mask, self.popularity, 0.0)
        if not np.any(scores > 0):
            return self.popularity.copy()
        return scale_max(scores)

    def _category_name(self, item_id: int) -> str:
        dataset = self._require_dataset()
        position = dataset.item_positions.get(item_id)
        if position is None:
            return "votre domaine"
        category = int(dataset.item_categories[position])
        return dataset.category_names.get(category, "votre domaine")

    def _reason(self, user_id: int, item_id: int, score: float) -> tuple[str, str]:
        """Raison par défaut, utilisée par les algorithmes non personnalisés."""
        dataset = self._require_dataset()
        position = dataset.item_positions.get(item_id)
        interests = dataset.user_interests.get(user_id, frozenset())
        if position is not None and int(dataset.item_categories[position]) in interests:
            return reasons.interest_match(self._category_name(item_id))
        if dataset.has_interactions(user_id):
            return reasons.popular()
        return reasons.cold_start()

    def _require_dataset(self) -> Dataset:
        if self.dataset is None:
            raise RuntimeError("le modèle doit être entraîné avant utilisation")
        return self.dataset
