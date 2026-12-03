"""Contrat des 6 algorithmes sur un jeu synthétique (hors base)."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import sparse

from app.recsys.dataset import Dataset
from app.recsys.features import build_categorical_features, build_embeddings, build_item_features
from app.recsys.registry import ALGORITHM_NAMES, fit_models


def _dataset() -> Dataset:
    titles = [
        "Python data",
        "Python avancé",
        "React web",
        "React avancé",
        "SQL bases",
        "SQL avancé",
        "Machine learning",
        "Apprentissage profond",
    ]
    texts = [
        "python data science analyse",
        "python avance data pipeline",
        "react javascript interface web",
        "react avance web application",
        "sql base de donnees requetes",
        "sql avance optimisation donnees",
        "machine learning python modele",
        "deep learning reseaux neurones",
    ]
    user_ids = np.arange(1, 8, dtype=np.int64)
    item_ids = np.arange(1, 9, dtype=np.int64)
    rows = [0, 0, 0, 1, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5]
    cols = [0, 1, 6, 0, 2, 6, 2, 3, 4, 5, 0, 4, 6, 7]
    data = [3.0, 2.0, 4.0, 1.0, 2.0, 3.0, 2.0, 1.0, 3.0, 2.0, 1.0, 2.0, 3.0, 4.0]
    interactions = sparse.csr_matrix((data, (rows, cols)), shape=(7, 8), dtype=np.float64)
    ratings = sparse.csr_matrix(
        ([5.0, 4.0, 4.0, 5.0, 3.0, 4.0], ([0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 6])),
        shape=(7, 8),
        dtype=np.float64,
    )
    return Dataset(
        user_ids=user_ids,
        item_ids=item_ids,
        interactions=interactions,
        ratings=ratings,
        item_text_features=build_item_features(texts, max_features=80),
        item_categorical_features=build_categorical_features(
            [1, 1, 2, 2, 3, 3, 4, 4],
            [
                "debutant",
                "avance",
                "debutant",
                "avance",
                "debutant",
                "avance",
                "debutant",
                "avance",
            ],
            ["fr"] * 8,
            [120, 240, 180, 300, 90, 360, 480, 600],
            [4.2, 4.6, 3.8, 4.7, 4.1, 4.4, 4.8, 4.9],
        ),
        item_embeddings=build_embeddings(texts, dimensions=16, max_features=500),
        item_categories=np.array([1, 1, 2, 2, 3, 3, 4, 4], dtype=np.int64),
        item_titles=titles,
        category_names={1: "Data Science", 2: "Développement web", 3: "Bases de données", 4: "IA"},
        user_interests={6: frozenset({2}), 7: frozenset()},
        global_mean_rating=4.1667,
    )


@pytest.fixture(scope="module")
def models() -> dict:
    return fit_models(
        _dataset(),
        hybrid_weights={
            "content": 0.15,
            "tfidf": 0.15,
            "embeddings": 0.15,
            "item_cf": 0.30,
            "svd": 0.25,
        },
        seed=42,
    )


def test_dataset_fingerprint_is_stable() -> None:
    assert _dataset().fingerprint == _dataset().fingerprint


@pytest.mark.parametrize("algo", ALGORITHM_NAMES)
def test_recommend_excludes_seen_and_is_deterministic(models: dict, algo: str) -> None:
    model = models[algo]
    first = model.recommend(1, k=5)
    second = model.recommend(1, k=5)
    seen = _dataset().seen_items[1]
    assert [item.item_id for item in first] == [item.item_id for item in second]
    assert all(item.item_id not in seen for item in first)
    assert all(1 <= item.item_id <= 8 for item in first)
    assert all(item.reason and item.reason_code for item in first)


@pytest.mark.parametrize("algo", ALGORITHM_NAMES)
def test_cold_start_user_gets_recommendations(models: dict, algo: str) -> None:
    # user 7 exists in dataset but has no interactions? user_ids 1..7; interactions rows go up to 5
    items = models[algo].recommend(7, k=3)
    assert len(items) == 3
    assert all(
        item.reason_code in {"cold_start", "popular", "interest_match", "hybrid"} for item in items
    )


@pytest.mark.parametrize("algo", ALGORITHM_NAMES)
def test_unknown_user_uses_cold_start(models: dict, algo: str) -> None:
    items = models[algo].recommend(999, k=3)
    assert len(items) == 3


def test_interest_boosts_cold_start(models: dict) -> None:
    # user 6 has interest in category 2 (web, items 3,4) and no history
    items = models["content"].recommend(6, k=4)
    top = [item.item_id for item in items[:2]]
    assert 3 in top or 4 in top


@pytest.mark.parametrize("algo", ALGORITHM_NAMES)
def test_similar_items_excludes_source(models: dict, algo: str) -> None:
    items = models[algo].similar_items(1, k=3)
    assert all(item.item_id != 1 for item in items)
    assert 1 <= len(items) <= 3


def test_svd_predicts_rating_in_range(models: dict) -> None:
    svd = models["svd"]
    prediction = svd.predict_rating(1, 2)
    assert 1.0 <= prediction <= 5.0
    assert 1.0 <= svd.predict_rating(999, 999) <= 5.0
    assert svd.train_rmse >= 0.0
