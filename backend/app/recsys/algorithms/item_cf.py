"""Filtrage collaboratif item-item (similarité cosinus).

Principe
--------
Deux cours sont proches s'ils sont suivis par les mêmes apprenants. On construit
la similarité cosinus entre colonnes de la matrice implicite, puis on score un
utilisateur par la somme des similarités de ses cours pondérée par ses
interactions.

Formule
-------
``sim(i, j) = (x_i · x_j) / (||x_i|| ||x_j||)``
``score(u, j) = Σ_{i ∈ historique(u)} w(u, i) · sim(i, j)``, puis normalisation
min-max.

Complexité
----------
Entraînement ``O(n_items² · n_users)`` (matrice 300 x 300 sur le seed) ;
recommandation ``O(nnz(u) · n_items)``.

Limites
-------
Sensible à la popularité et aux cours froids (similarité nulle → repli
catégorie/popularité) ; la matrice devient coûteuse si le catalogue dépasse
quelques dizaines de milliers de cours.
"""

from __future__ import annotations

import numpy as np

from app.recsys import reasons
from app.recsys.base import FloatArray, Recommender, min_max
from app.recsys.dataset import Dataset


class ItemCFRecommender(Recommender):
    name = "item_cf"
    label = "Collaboratif item-item"
    description = (
        "Calcule la similarité entre cours à partir des apprenants qui les suivent, "
        "puis recommande les voisins des cours déjà consultés."
    )
    requires_ratings = False

    def __init__(self) -> None:
        super().__init__()
        self.similarity: FloatArray | None = None

    def _fit(self, dataset: Dataset) -> None:
        matrix = dataset.interactions.astype(np.float64).tocsr()
        norms = np.sqrt(np.asarray(matrix.multiply(matrix).sum(axis=0)).ravel())
        norms[norms == 0] = 1.0
        normalized = matrix.multiply(1.0 / norms).tocsr()
        similarity = np.asarray((normalized.T @ normalized).toarray(), dtype=np.float64)
        np.fill_diagonal(similarity, 1.0)
        self.similarity = similarity

    def _raw_scores(self, user_id: int) -> FloatArray:
        if self.similarity is None:
            raise RuntimeError("le modèle doit être entraîné avant utilisation")
        dataset = self._require_dataset()
        position = dataset.user_positions[user_id]
        row = dataset.interactions.getrow(position)
        scores = np.asarray(row @ self.similarity).ravel().astype(np.float64)
        return min_max(scores)

    def _similar_scores(self, item_id: int) -> FloatArray:
        if self.similarity is None:
            raise RuntimeError("le modèle doit être entraîné avant utilisation")
        dataset = self._require_dataset()
        position = dataset.item_positions[item_id]
        return np.asarray(self.similarity[position], dtype=np.float64)

    def _reason(self, user_id: int, item_id: int, score: float) -> tuple[str, str]:
        if self.similarity is None:
            return super()._reason(user_id, item_id, score)
        dataset = self._require_dataset()
        history = dataset.history_positions(user_id)
        position = dataset.item_positions.get(item_id)
        if history and position is not None:
            similarities = self.similarity[position, history]
            best_index = int(np.argmax(similarities))
            if float(similarities[best_index]) > 0:
                anchor = dataset.item_titles[history[best_index]]
                return reasons.similar_to_history(anchor)
        return super()._reason(user_id, item_id, score)
