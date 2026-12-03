"""Découpage temporel par utilisateur pour l'évaluation hors ligne.

Le split est **temporel** (jamais aléatoire) : pour chaque utilisateur éligible,
les 80 % d'événements les plus anciens forment l'entraînement et les 20 % les plus
récents forment le test. Seuls les utilisateurs ayant au moins ``min_events``
événements participent à l'évaluation de ranking.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class UserSplit:
    """Résultat du split pour un utilisateur éligible."""

    user_id: int
    train_course_ids: frozenset[int]
    test_course_ids: frozenset[int]
    relevant: frozenset[int]


@dataclass(frozen=True, slots=True)
class RatingSplit:
    """Note explicite retenue pour RMSE/MAE (partie test)."""

    user_id: int
    course_id: int
    score: float


def temporal_split(
    events: list[tuple[int, int, float]],
    *,
    min_events: int = 5,
    train_ratio: float = 0.8,
) -> list[UserSplit]:
    """Construit un split 80/20 temporel par utilisateur.

    Paramètres
    ----------
    events
        Liste ``(user_id, course_id, timestamp)`` ; le timestamp est un nombre
        comparable (epoch). L'ordre d'entrée n'importe pas.
    min_events
        Nombre minimal d'événements pour qu'un utilisateur soit évalué.
    train_ratio
        Part des événements les plus anciens affectée à l'entraînement.
    """
    if not 0.0 < train_ratio < 1.0:
        raise ValueError("train_ratio doit être compris entre 0 et 1 (exclus)")

    grouped: dict[int, list[tuple[float, int]]] = {}
    for user_id, course_id, timestamp in events:
        grouped.setdefault(int(user_id), []).append((float(timestamp), int(course_id)))

    splits: list[UserSplit] = []
    for user_id, rows in grouped.items():
        if len(rows) < min_events:
            continue
        rows.sort(key=lambda row: (row[0], row[1]))
        cut = max(1, min(int(np.floor(len(rows) * train_ratio)), len(rows) - 1))
        train = {course_id for _, course_id in rows[:cut]}
        test = {course_id for _, course_id in rows[cut:]}
        relevant = test - train
        if not relevant:
            continue
        splits.append(
            UserSplit(
                user_id=user_id,
                train_course_ids=frozenset(train),
                test_course_ids=frozenset(test),
                relevant=frozenset(relevant),
            )
        )
    splits.sort(key=lambda split: split.user_id)
    return splits


def rating_temporal_split(
    ratings: list[tuple[int, int, float, float]],
    *,
    min_events: int = 2,
    train_ratio: float = 0.8,
) -> tuple[frozenset[tuple[int, int]], list[RatingSplit]]:
    """Sépare les notes explicites en train (à exclure du test) et test.

    Retourne les paires ``(user, course)`` vues en train et les notes de test.
    Les utilisateurs avec moins de ``min_events`` notes ne contribuent pas au RMSE
    de test (mais leurs notes restent utilisables côté entraînement global).
    """
    grouped: dict[int, list[tuple[float, int, float]]] = {}
    for user_id, course_id, score, timestamp in ratings:
        grouped.setdefault(int(user_id), []).append(
            (float(timestamp), int(course_id), float(score))
        )

    train_pairs: set[tuple[int, int]] = set()
    test_rows: list[RatingSplit] = []
    for user_id, rows in grouped.items():
        rows.sort(key=lambda row: (row[0], row[1]))
        if len(rows) < min_events:
            for _, course_id, _ in rows:
                train_pairs.add((user_id, course_id))
            continue
        cut = max(1, min(int(np.floor(len(rows) * train_ratio)), len(rows) - 1))
        for _, course_id, _ in rows[:cut]:
            train_pairs.add((user_id, course_id))
        for _, course_id, score in rows[cut:]:
            test_rows.append(RatingSplit(user_id=user_id, course_id=course_id, score=score))

    test_rows.sort(key=lambda row: (row.user_id, row.course_id))
    return frozenset(train_pairs), test_rows
