"""Hybride : combinaison pondérée de contenu et de filtrage collaboratif.

Principe
--------
Chaque composant produit un vecteur de scores ; chaque vecteur est normalisé
min-max puis pondéré par les poids de configuration (somme = 1). Le classement
final agrège contenu, item-CF, user-CF et factorisation matricielle.

Formule
-------
``score(u, i) = Σ_c w_c · minmax(score_c(u, i))`` avec ``Σ_c w_c = 1``.

Complexité
----------
Entraînement = somme des composants ; recommandation = somme des composants
``O(4 · n_items)`` après les scores.

Limites
-------
Les poids sont statiques (pas d'apprentissage des poids) ; un composant défaillant
dégrade l'ensemble ; la normalisation par utilisateur rend les scores relatifs et
non comparables entre apprenants.
"""

from __future__ import annotations

import numpy as np

from app.recsys import reasons
from app.recsys.base import FloatArray, Recommender, min_max
from app.recsys.dataset import Dataset

COMPONENT_NAMES = ("content", "item_cf", "user_cf", "mf")


class HybridRecommender(Recommender):
    name = "hybrid"
    label = "Hybride"
    description = (
        "Combine contenu, item-CF, user-CF et factorisation matricielle avec des "
        "poids configurables, pour équilibrer découverte et personnalisation."
    )
    requires_ratings = False

    def __init__(
        self,
        *,
        components: dict[str, Recommender],
        weights: dict[str, float],
    ) -> None:
        super().__init__()
        if set(components) != set(COMPONENT_NAMES):
            raise ValueError(
                f"composants attendus : {sorted(COMPONENT_NAMES)}, reçu {sorted(components)}"
            )
        if set(weights) != set(COMPONENT_NAMES):
            raise ValueError(f"poids attendus : {sorted(COMPONENT_NAMES)}, reçu {sorted(weights)}")
        if any(weight < 0 for weight in weights.values()):
            raise ValueError("les poids doivent être positifs ou nuls")
        if abs(sum(weights.values()) - 1.0) > 1e-6:
            raise ValueError("les poids doivent sommer à 1.0")
        self.components = components
        self.weights = dict(weights)

    def _fit(self, dataset: Dataset) -> None:
        for component in self.components.values():
            if not component.fitted:
                component.fit(dataset)
            elif component.dataset is not dataset:
                raise ValueError("tous les composants doivent partager le même dataset")

    def _combined(self, user_id: int) -> FloatArray:
        dataset = self._require_dataset()
        total = np.zeros(int(dataset.item_ids.size), dtype=np.float64)
        for name, weight in self.weights.items():
            if weight <= 0:
                continue
            component = self.components[name]
            total += weight * min_max(component.scores_for(user_id))
        return min_max(total)

    def _raw_scores(self, user_id: int) -> FloatArray:
        return self._combined(user_id)

    def _cold_scores(self, user_id: int) -> FloatArray:
        return self._combined(user_id)

    def _similar_scores(self, item_id: int) -> FloatArray:
        dataset = self._require_dataset()
        total = np.zeros(int(dataset.item_ids.size), dtype=np.float64)
        for name, weight in self.weights.items():
            if weight <= 0:
                continue
            component = self.components[name]
            total += weight * min_max(component.similar_scores(item_id))
        return min_max(total)

    def _reason(self, user_id: int, item_id: int, score: float) -> tuple[str, str]:
        dataset = self._require_dataset()
        position = dataset.item_positions.get(item_id)
        interests = dataset.user_interests.get(user_id, frozenset())
        if position is not None and int(dataset.item_categories[position]) in interests:
            return reasons.interest_match(self._category_name(item_id))
        if not dataset.has_interactions(user_id):
            return reasons.cold_start()
        return reasons.hybrid()
