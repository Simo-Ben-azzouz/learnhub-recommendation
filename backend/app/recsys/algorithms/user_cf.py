"""Filtrage collaboratif user-user (voisinage cosinus).

Principe
--------
Deux apprenants sont proches s'ils ont suivi les mêmes cours. On garde les
``N`` voisins les plus similaires de chaque utilisateur, puis on agrège leurs
interactions pour scorer les cours que l'utilisateur n'a pas encore vus.

Formule
-------
``sim(u, v) = cos(x_u, x_v)``
``score(u, j) = Σ_{v ∈ voisins(u)} sim(u, v) · x_{v, j} / Σ_v |sim(u, v)|``,
puis normalisation min-max.

Complexité
----------
Entraînement ``O(n_users² · n_items)`` (matrice 2 000 x 2 000 sur le seed, ~16 Mo
en float32) ; recommandation ``O(N · n_items)``.

Limites
-------
Coût mémoire quadratique en nombre d'utilisateurs ; sensible aux apprenants très
actifs ; les utilisateurs froids retombent sur la popularité.
"""

from __future__ import annotations

import numpy as np

from app.recsys import reasons
from app.recsys.base import FloatArray, Recommender, min_max
from app.recsys.dataset import Dataset


class UserCFRecommender(Recommender):
    name = "user_cf"
    label = "Collaboratif utilisateur-utilisateur"
    description = (
        "Trouve les apprenants aux goûts proches et recommande les cours qu'ils ont "
        "suivis, pondérés par la similarité de leur profil."
    )
    requires_ratings = False

    def __init__(self, *, neighbours: int = 40) -> None:
        super().__init__()
        self.neighbours = neighbours
        self.user_similarity: FloatArray | None = None
        self.item_similarity: FloatArray | None = None

    def _fit(self, dataset: Dataset) -> None:
        matrix = dataset.interactions.astype(np.float64).tocsr()
        row_norms = np.sqrt(np.asarray(matrix.multiply(matrix).sum(axis=1)).ravel())
        row_norms[row_norms == 0] = 1.0
        normalized = matrix.multiply(1.0 / row_norms[:, None]).tocsr()

        similarity = np.asarray((normalized @ normalized.T).toarray(), dtype=np.float64)
        np.fill_diagonal(similarity, 0.0)

        user_count = similarity.shape[0]
        keep = min(self.neighbours, max(user_count - 1, 0))
        if keep > 0 and keep < user_count:
            candidates = np.argpartition(-similarity, keep, axis=1)[:, :keep]
            masked = np.zeros_like(similarity)
            rows = np.arange(user_count)[:, None]
            masked[rows, candidates] = similarity[rows, candidates]
            similarity = masked
        self.user_similarity = similarity

        column_norms = np.sqrt(np.asarray(matrix.multiply(matrix).sum(axis=0)).ravel())
        column_norms[column_norms == 0] = 1.0
        by_item = matrix.multiply(1.0 / column_norms).tocsr()
        item_similarity = np.asarray((by_item.T @ by_item).toarray(), dtype=np.float64)
        np.fill_diagonal(item_similarity, 1.0)
        self.item_similarity = item_similarity

    def _raw_scores(self, user_id: int) -> FloatArray:
        if self.user_similarity is None:
            raise RuntimeError("le modèle doit être entraîné avant utilisation")
        dataset = self._require_dataset()
        position = dataset.user_positions[user_id]
        similarities = self.user_similarity[position]
        denominator = float(np.abs(similarities).sum())
        if denominator <= 0:
            return self._cold_scores(user_id)
        weighted = np.asarray(dataset.interactions.T.dot(similarities), dtype=np.float64)
        return min_max(weighted / denominator)

    def _similar_scores(self, item_id: int) -> FloatArray:
        if self.item_similarity is None:
            raise RuntimeError("le modèle doit être entraîné avant utilisation")
        dataset = self._require_dataset()
        position = dataset.item_positions[item_id]
        return np.asarray(self.item_similarity[position], dtype=np.float64)

    def _reason(self, user_id: int, item_id: int, score: float) -> tuple[str, str]:
        dataset = self._require_dataset()
        if dataset.has_interactions(user_id):
            return reasons.similar_learners()
        return super()._reason(user_id, item_id, score)
