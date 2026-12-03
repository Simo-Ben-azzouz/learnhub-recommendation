"""Construction du `Dataset` pur à partir de PostgreSQL."""

from __future__ import annotations

from datetime import datetime

import numpy as np
from scipy import sparse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User, UserInterest
from app.catalog.models import Category, Course
from app.learning.models import Interaction, Rating
from app.recsys.dataset import Dataset
from app.recsys.features import (
    build_categorical_features,
    build_embeddings,
    build_item_features,
)

INTERACTION_WEIGHTS: dict[str, float] = {
    "view": 1.0,
    "enroll": 3.0,
    "complete_lesson": 2.0,
    "rate": 4.0,
}


def build_dataset(
    session: Session,
    *,
    cutoff: datetime | None = None,
    exclude_pairs: frozenset[tuple[int, int]] = frozenset(),
    exclude_rating_pairs: frozenset[tuple[int, int]] = frozenset(),
) -> Dataset:
    """Lit le catalogue et les interactions, puis retourne un instantané numpy.

    ``cutoff`` exclut strictement les événements postérieurs (évaluation
    temporelle). ``exclude_pairs`` et ``exclude_rating_pairs`` masquent des
    couples utilisateur/cours précis, ce qui permet de retirer le jeu de test
    sans fuite. ``None`` utilise toutes les données.
    """
    category_names = {
        int(category_id): name
        for category_id, name in session.execute(
            select(Category.id, Category.name).order_by(Category.id)
        ).all()
    }

    course_rows = session.execute(
        select(
            Course.id,
            Course.title,
            Course.description,
            Course.category_id,
            Course.level,
            Course.language,
            Course.duration_minutes,
            Course.rating_avg,
        ).order_by(Course.id)
    ).all()
    user_ids = np.asarray(session.scalars(select(User.id).order_by(User.id)).all(), dtype=np.int64)
    item_ids = np.asarray([int(row.id) for row in course_rows], dtype=np.int64)
    user_positions = {int(user_id): position for position, user_id in enumerate(user_ids)}
    item_positions = {int(item_id): position for position, item_id in enumerate(item_ids)}

    interaction_statement = select(Interaction.user_id, Interaction.course_id, Interaction.type)
    rating_statement = select(Rating.user_id, Rating.course_id, Rating.score)
    if cutoff is not None:
        interaction_statement = interaction_statement.where(Interaction.created_at < cutoff)
        rating_statement = rating_statement.where(Rating.created_at < cutoff)

    interaction_users: list[int] = []
    interaction_items: list[int] = []
    interaction_values: list[float] = []
    for user_id, course_id, event_type in session.execute(interaction_statement).all():
        pair = (int(user_id), int(course_id))
        if pair in exclude_pairs:
            continue
        user_position = user_positions.get(pair[0])
        item_position = item_positions.get(pair[1])
        if user_position is None or item_position is None:
            continue
        interaction_users.append(user_position)
        interaction_items.append(item_position)
        interaction_values.append(INTERACTION_WEIGHTS.get(str(event_type), 1.0))

    interactions = sparse.csr_matrix(
        (interaction_values, (interaction_users, interaction_items)),
        shape=(int(user_ids.size), int(item_ids.size)),
        dtype=np.float64,
    )
    if interactions.nnz:
        interactions.data = np.log1p(interactions.data)

    rating_users: list[int] = []
    rating_items: list[int] = []
    rating_values: list[float] = []
    for user_id, course_id, score in session.execute(rating_statement).all():
        pair = (int(user_id), int(course_id))
        if pair in exclude_rating_pairs:
            continue
        user_position = user_positions.get(pair[0])
        item_position = item_positions.get(pair[1])
        if user_position is None or item_position is None:
            continue
        rating_users.append(user_position)
        rating_items.append(item_position)
        rating_values.append(float(score))

    ratings = sparse.csr_matrix(
        (rating_values, (rating_users, rating_items)),
        shape=(int(user_ids.size), int(item_ids.size)),
        dtype=np.float64,
    )

    texts = [
        " ".join(
            [
                str(row.title),
                category_names.get(int(row.category_id), ""),
                str(row.level),
                str(row.language),
                " ".join(str(row.description).split()),
            ]
        )
        for row in course_rows
    ]

    interests: dict[int, set[int]] = {}
    for user_id, category_id in session.execute(
        select(UserInterest.user_id, UserInterest.category_id)
    ).all():
        interests.setdefault(int(user_id), set()).add(int(category_id))

    global_mean = float(np.mean(rating_values)) if rating_values else 3.5

    return Dataset(
        user_ids=user_ids,
        item_ids=item_ids,
        interactions=interactions,
        ratings=ratings,
        item_text_features=build_item_features(texts),
        item_categorical_features=build_categorical_features(
            [int(row.category_id) for row in course_rows],
            [str(row.level) for row in course_rows],
            [str(row.language) for row in course_rows],
            [int(row.duration_minutes) for row in course_rows],
            [float(row.rating_avg) for row in course_rows],
        ),
        item_embeddings=build_embeddings(texts),
        item_categories=np.asarray([int(row.category_id) for row in course_rows], dtype=np.int64),
        item_titles=[str(row.title) for row in course_rows],
        category_names=category_names,
        user_interests={
            user_id: frozenset(categories) for user_id, categories in interests.items()
        },
        global_mean_rating=global_mean,
    )
