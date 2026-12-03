"""Métriques d'évaluation hors ligne (ranking, prédiction, au-delà de la précision).

Toutes les fonctions sont pures et déterministes. Les listes de recommandations
sont supposées triées par score décroissant.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray
from scipy import sparse

FloatArray = NDArray[np.float64]


def precision_at_k(ranked: Sequence[int], relevant: set[int] | frozenset[int], k: int) -> float:
    """Part des K premiers résultats qui sont pertinents."""
    if k <= 0:
        return 0.0
    top = ranked[:k]
    return sum(1 for item_id in top if item_id in relevant) / k


def recall_at_k(ranked: Sequence[int], relevant: set[int] | frozenset[int], k: int) -> float:
    """Part des items pertinents retrouvés dans les K premiers résultats."""
    if not relevant or k <= 0:
        return 0.0
    top = ranked[:k]
    return sum(1 for item_id in top if item_id in relevant) / len(relevant)


def ndcg_at_k(ranked: Sequence[int], relevant: set[int] | frozenset[int], k: int) -> float:
    """Gain cumulatif actualisé normalisé (pertinence binaire)."""
    if not relevant or k <= 0:
        return 0.0
    dcg = 0.0
    for index, item_id in enumerate(ranked[:k], start=1):
        if item_id in relevant:
            dcg += 1.0 / math.log2(index + 1)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(index + 1) for index in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0


def average_precision(
    ranked: Sequence[int], relevant: set[int] | frozenset[int], k: int | None = None
) -> float:
    """Précision moyenne (AP) ; ``k=None`` évalue toute la liste."""
    if not relevant:
        return 0.0
    items = ranked[:k] if k is not None else ranked
    hits = 0
    score = 0.0
    for index, item_id in enumerate(items, start=1):
        if item_id in relevant:
            hits += 1
            score += hits / index
    return score / min(len(relevant), len(items) or 1) if hits else 0.0


def rmse(predictions: Sequence[float], actuals: Sequence[float]) -> float:
    """Racine de l'erreur quadratique moyenne."""
    if not predictions:
        return 0.0
    pred = np.asarray(predictions, dtype=np.float64)
    true = np.asarray(actuals, dtype=np.float64)
    return float(np.sqrt(np.mean((pred - true) ** 2)))


def mae(predictions: Sequence[float], actuals: Sequence[float]) -> float:
    """Erreur absolue moyenne."""
    if not predictions:
        return 0.0
    pred = np.asarray(predictions, dtype=np.float64)
    true = np.asarray(actuals, dtype=np.float64)
    return float(np.mean(np.abs(pred - true)))


def coverage(all_recommendations: Sequence[Sequence[int]], catalog_size: int) -> float:
    """Fraction du catalogue recommandée au moins une fois."""
    if catalog_size <= 0:
        return 0.0
    recommended = {item_id for ranked in all_recommendations for item_id in ranked}
    return len(recommended) / catalog_size


def intra_list_diversity(
    ranked: Sequence[int],
    item_positions: dict[int, int],
    item_features: sparse.csr_matrix,
) -> float:
    """Diversité moyenne d'une liste : ``1 - similarité cosinus moyenne`` entre paires."""
    positions = [item_positions[item_id] for item_id in ranked if item_id in item_positions]
    if len(positions) < 2:
        return 0.0
    vectors = item_features[positions]
    gram = (vectors @ vectors.T).toarray()
    norms = np.sqrt(np.clip(np.diag(gram), 1e-12, None))
    similarities = gram / np.outer(norms, norms)
    upper = similarities[np.triu_indices_from(similarities, k=1)]
    if upper.size == 0:
        return 0.0
    return float(np.clip(1.0 - np.mean(upper), 0.0, 1.0))


def mean(values: Sequence[float]) -> float:
    return float(np.mean(values)) if values else 0.0
