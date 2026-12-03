"""Popularité : baseline non personnalisée, robuste et interprétable.

Principe
--------
Classer les cours par volume d'interactions pondérées (vues, inscriptions,
complétions, notes). Aucun historique individuel n'est utilisé.

Formule
-------
``score(i) = normalise(Σ_u poids(u, i))`` où ``poids`` est le log1p de la somme
pondérée par type d'événement.

Complexité
----------
Entraînement ``O(nnz)`` ; recommandation ``O(n_items)`` (tri inclus
``O(n_items log n_items)``).

Limites
-------
Effet riche-get-riche, aucune personnalisation, les cours froids ne remontent
jamais. Sert de repli de cold-start pour les autres algorithmes.
"""

from __future__ import annotations

from app.recsys import reasons
from app.recsys.base import FloatArray, Recommender
from app.recsys.dataset import Dataset


class PopularityRecommender(Recommender):
    name = "popularity"
    label = "Popularité"
    description = (
        "Classe les cours les plus suivis. Baseline non personnalisée, utilisée "
        "comme repli de démarrage à froid."
    )
    requires_ratings = False

    def _fit(self, dataset: Dataset) -> None:
        return None

    def _raw_scores(self, user_id: int) -> FloatArray:
        return self.popularity.copy()

    def _similar_scores(self, item_id: int) -> FloatArray:
        return self._category_popularity(item_id)

    def _reason(self, user_id: int, item_id: int, score: float) -> tuple[str, str]:
        dataset = self._require_dataset()
        position = dataset.item_positions.get(item_id)
        interests = dataset.user_interests.get(user_id, frozenset())
        if position is not None and int(dataset.item_categories[position]) in interests:
            return reasons.interest_match(self._category_name(item_id))
        return super()._reason(user_id, item_id, score)
