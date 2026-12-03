"""Filtrage basé sur le contenu catégoriel.

Principe
--------
Chaque cours est représenté par ses attributs structurés : catégorie, niveau,
langue, tranche de durée et palier de note. Le profil d'un apprenant est la
moyenne pondérée des vecteurs des cours qu'il a suivis ; les cours sont classés
par similarité cosinus avec ce profil. Les centres d'intérêt déclarés servent de
signal de démarrage à froid.

Formule
-------
``profil(u) = normalise(Σ_i w(u, i) · x_i)`` puis
``score(u, j) = cos(profil(u), x_j)``.

Complexité
----------
Entraînement ``O(n_items · d)`` (features construites une fois) ; recommandation
``O(n_items · d)`` avec ``d`` = nombre d'attributs (≈ 30).

Limites
-------
Ne découvre pas les goûts transversaux à une catégorie ; ignore le texte des
descriptions ; un catalogue aux attributs pauvres produit des scores grossiers.
"""

from __future__ import annotations

import numpy as np

from app.recsys import reasons
from app.recsys.base import FloatArray, Recommender, min_max
from app.recsys.dataset import Dataset


class ContentBasedRecommender(Recommender):
    name = "content"
    label = "Content-Based Filtering"
    description = (
        "Compare les attributs structurés des cours (catégorie, niveau, langue, durée, "
        "note) au profil des cours suivis et aux centres d'intérêt déclarés."
    )
    requires_ratings = False

    def _fit(self, dataset: Dataset) -> None:
        return None

    def _raw_scores(self, user_id: int) -> FloatArray:
        dataset = self._require_dataset()
        position = dataset.user_positions[user_id]
        row = dataset.interactions.getrow(position)
        profile = np.asarray(
            (row @ dataset.item_categorical_features).toarray(), dtype=np.float64
        ).ravel()
        norm = float(np.linalg.norm(profile))
        if norm > 0:
            profile = profile / norm

        scores = np.asarray(dataset.item_categorical_features @ profile, dtype=np.float64).ravel()
        interests = dataset.user_interests.get(user_id, frozenset())
        if interests:
            mask = np.isin(dataset.item_categories, list(interests))
            scores = scores + 0.15 * mask.astype(np.float64)
        return min_max(scores)

    def _cold_scores(self, user_id: int) -> FloatArray:
        dataset = self._require_dataset()
        interests = dataset.user_interests.get(user_id, frozenset())
        if not interests:
            return super()._cold_scores(user_id)
        mask = np.isin(dataset.item_categories, list(interests)).astype(np.float64)
        return min_max(mask + 0.25 * self.popularity)

    def _similar_scores(self, item_id: int) -> FloatArray:
        dataset = self._require_dataset()
        position = dataset.item_positions[item_id]
        vector = dataset.item_categorical_features.getrow(position)
        scores = np.asarray(
            (dataset.item_categorical_features @ vector.T).toarray(), dtype=np.float64
        ).ravel()
        return min_max(scores)

    def _reason(self, user_id: int, item_id: int, score: float) -> tuple[str, str]:
        dataset = self._require_dataset()
        position = dataset.item_positions.get(item_id)
        interests = dataset.user_interests.get(user_id, frozenset())
        if position is not None and int(dataset.item_categories[position]) in interests:
            return reasons.interest_match(self._category_name(item_id))
        if dataset.has_interactions(user_id):
            return reasons.similar_content(self._category_name(item_id))
        return super()._reason(user_id, item_id, score)
