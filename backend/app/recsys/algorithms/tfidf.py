"""TF-IDF : similarité lexicale entre le texte des cours et l'historique.

Principe
--------
Titre, catégorie, niveau et description sont vectorisés en TF-IDF (mots et
bigrammes, accents normalisés, TF sous-linéaire, normalisation L2). Le profil
d'un apprenant est la somme pondérée des vecteurs des cours consultés ; le
classement se fait par cosinus.

Formule
-------
``tfidf(t, d) = (1 + log tf(t, d)) · log(N / df(t))`` puis
``score(u, j) = cos(Σ_i w(u, i) · x_i, x_j)``.

Complexité
----------
Entraînement ``O(nnz · V)`` ; recommandation ``O(n_items · V)`` avec ``V`` =
taille du vocabulaire (plafonnée à 2 000 termes).

Limites
-------
Strictement lexical : deux cours synonymes peuvent ne pas se rejoindre. Le
vocabulaire est figé à l'entraînement ; un nouveau cours hors vocabulaire obtient
un profil pauvre.
"""

from __future__ import annotations

import numpy as np

from app.recsys import reasons
from app.recsys.base import FloatArray, Recommender, min_max
from app.recsys.dataset import Dataset


class TfIdfRecommender(Recommender):
    name = "tfidf"
    label = "TF-IDF"
    description = (
        "Vectorise titre et description en TF-IDF de mots et bigrammes, puis compare "
        "le texte des cours au profil textuel des cours suivis."
    )
    requires_ratings = False

    def _fit(self, dataset: Dataset) -> None:
        return None

    def _raw_scores(self, user_id: int) -> FloatArray:
        dataset = self._require_dataset()
        position = dataset.user_positions[user_id]
        row = dataset.interactions.getrow(position)
        profile = np.asarray((row @ dataset.item_text_features).toarray(), dtype=np.float64).ravel()
        norm = float(np.linalg.norm(profile))
        if norm > 0:
            profile = profile / norm
        scores = np.asarray(dataset.item_text_features @ profile, dtype=np.float64).ravel()
        return min_max(scores)

    def _cold_scores(self, user_id: int) -> FloatArray:
        dataset = self._require_dataset()
        interests = dataset.user_interests.get(user_id, frozenset())
        if not interests:
            return super()._cold_scores(user_id)
        mask = np.isin(dataset.item_categories, list(interests)).astype(np.float64)
        return min_max(mask + 0.2 * self.popularity)

    def _similar_scores(self, item_id: int) -> FloatArray:
        dataset = self._require_dataset()
        position = dataset.item_positions[item_id]
        vector = dataset.item_text_features.getrow(position)
        scores = np.asarray(
            (dataset.item_text_features @ vector.T).toarray(), dtype=np.float64
        ).ravel()
        return min_max(scores)

    def _reason(self, user_id: int, item_id: int, score: float) -> tuple[str, str]:
        dataset = self._require_dataset()
        if dataset.has_interactions(user_id):
            return reasons.textual_similarity(self._category_name(item_id))
        return super()._reason(user_id, item_id, score)
