"""Embeddings denses : similarité sémantique latente par SVD de sous-mots.

Principe
--------
Un TF-IDF de caractères (3-5) capture la morphologie et les variantes lexicales.
Une SVD tronquée projette ces vecteurs creux dans un espace dense de 96
dimensions ; les lignes sont normalisées L2. Le profil d'un apprenant est la
moyenne pondérée de ses cours, comparée aux cours par produit scalaire.

Formule
-------
``E = SVD(TF-IDF_char(cours))``, ``e_i = E_i / ||E_i||`` puis
``score(u, j) = cos(Σ_i w(u, i) · e_i, e_j)``.

Complexité
----------
Entraînement ``O(nnz · k)`` (SVD randomisée) ; recommandation
``O(n_items · k)`` avec ``k = 96``.

Limites
-------
Sémantique latente apprise sur le seul catalogue : pas de connaissance externe
ni de contexte de phrase. Les mots rares ou les nouveaux cours restent mal
représentés tant qu'ils ne partagent pas de sous-chaînes avec le catalogue.
"""

from __future__ import annotations

import numpy as np

from app.recsys import reasons
from app.recsys.base import FloatArray, Recommender, min_max
from app.recsys.dataset import Dataset
from app.recsys.features import embedding_similarity


class EmbeddingRecommender(Recommender):
    name = "embeddings"
    label = "Embeddings (LSA)"
    description = (
        "Projette les cours en vecteurs denses par SVD d'un TF-IDF de sous-mots, puis "
        "compare sémantiquement le profil de l'apprenant au catalogue."
    )
    requires_ratings = False

    def __init__(self, dimensions: int = 96, seed: int = 42) -> None:
        super().__init__()
        self.dimensions = dimensions
        self.seed = seed

    def _fit(self, dataset: Dataset) -> None:
        return None

    def _profile(self, user_id: int) -> FloatArray:
        dataset = self._require_dataset()
        position = dataset.user_positions[user_id]
        row = dataset.interactions.getrow(position)
        return np.asarray(row @ dataset.item_embeddings, dtype=np.float64).ravel()

    def _raw_scores(self, user_id: int) -> FloatArray:
        dataset = self._require_dataset()
        scores = embedding_similarity(dataset.item_embeddings, self._profile(user_id))
        return min_max(scores)

    def _cold_scores(self, user_id: int) -> FloatArray:
        return super()._cold_scores(user_id)

    def _similar_scores(self, item_id: int) -> FloatArray:
        dataset = self._require_dataset()
        position = dataset.item_positions[item_id]
        vector = dataset.item_embeddings[position]
        scores = embedding_similarity(dataset.item_embeddings, vector)
        return min_max(scores)

    def _reason(self, user_id: int, item_id: int, score: float) -> tuple[str, str]:
        dataset = self._require_dataset()
        if dataset.has_interactions(user_id):
            return reasons.semantic_similarity(self._category_name(item_id))
        return super()._reason(user_id, item_id, score)
