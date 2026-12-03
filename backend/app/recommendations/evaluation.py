"""Évaluation hors ligne : split temporel, entraînement, métriques, rapports."""

from __future__ import annotations

import csv
import json
import logging
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User, UserInterest
from app.catalog.models import Category, Course
from app.core.config import get_settings
from app.learning.models import Interaction, Rating
from app.recommendations.dataset import INTERACTION_WEIGHTS
from app.recsys import metrics
from app.recsys.dataset import Dataset
from app.recsys.features import build_item_features
from app.recsys.registry import ALGORITHM_NAMES, fit_models
from app.recsys.split import RatingSplit, UserSplit, rating_temporal_split, temporal_split

logger = logging.getLogger("learnhub.evaluation")

KS = (5, 10)


@dataclass(slots=True)
class EvaluationResult:
    algo: str
    n_users: int
    precision_at_5: float
    recall_at_5: float
    ndcg_at_5: float
    precision_at_10: float
    recall_at_10: float
    ndcg_at_10: float
    map_at_10: float
    coverage_at_10: float
    diversity_at_10: float
    rmse: float | None
    mae: float | None
    rating_test_count: int


@dataclass(slots=True)
class EvaluationReport:
    generated_at: str
    dataset_fingerprint: str
    split: dict[str, Any]
    results: list[EvaluationResult]
    notes: list[str]


def _event_rows(session: Session) -> list[tuple[int, int, float]]:
    rows = session.execute(
        select(Interaction.user_id, Interaction.course_id, Interaction.created_at).order_by(
            Interaction.user_id, Interaction.created_at, Interaction.id
        )
    ).all()
    return [
        (int(user_id), int(course_id), float(created_at.timestamp()))
        for user_id, course_id, created_at in rows
    ]


def _rating_rows(session: Session) -> list[tuple[int, int, float, float]]:
    rows = session.execute(
        select(Rating.user_id, Rating.course_id, Rating.score, Rating.created_at).order_by(
            Rating.user_id, Rating.created_at, Rating.id
        )
    ).all()
    return [
        (int(user_id), int(course_id), float(score), float(created_at.timestamp()))
        for user_id, course_id, score, created_at in rows
    ]


def _build_training_dataset(
    session: Session,
    *,
    excluded_pairs: frozenset[tuple[int, int]],
    excluded_rating_pairs: frozenset[tuple[int, int]],
) -> Dataset:
    """Construit un dataset d'entraînement en masquant les paires du test."""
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
        ).order_by(Course.id)
    ).all()
    user_ids = np.asarray(session.scalars(select(User.id).order_by(User.id)).all(), dtype=np.int64)
    item_ids = np.asarray([int(row.id) for row in course_rows], dtype=np.int64)
    user_positions = {int(user_id): pos for pos, user_id in enumerate(user_ids)}
    item_positions = {int(item_id): pos for pos, item_id in enumerate(item_ids)}

    interaction_users: list[int] = []
    interaction_items: list[int] = []
    interaction_values: list[float] = []
    for user_id, course_id, event_type in session.execute(
        select(Interaction.user_id, Interaction.course_id, Interaction.type)
    ).all():
        pair = (int(user_id), int(course_id))
        if pair in excluded_pairs:
            continue
        user_pos = user_positions.get(pair[0])
        item_pos = item_positions.get(pair[1])
        if user_pos is None or item_pos is None:
            continue
        interaction_users.append(user_pos)
        interaction_items.append(item_pos)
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
    for user_id, course_id, score in session.execute(
        select(Rating.user_id, Rating.course_id, Rating.score)
    ).all():
        pair = (int(user_id), int(course_id))
        if pair in excluded_rating_pairs:
            continue
        user_pos = user_positions.get(pair[0])
        item_pos = item_positions.get(pair[1])
        if user_pos is None or item_pos is None:
            continue
        rating_users.append(user_pos)
        rating_items.append(item_pos)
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

    return Dataset(
        user_ids=user_ids,
        item_ids=item_ids,
        interactions=interactions,
        ratings=ratings,
        item_features=build_item_features(texts),
        item_categories=np.asarray([int(row.category_id) for row in course_rows], dtype=np.int64),
        item_titles=[str(row.title) for row in course_rows],
        category_names=category_names,
        user_interests={
            user_id: frozenset(categories) for user_id, categories in interests.items()
        },
        global_mean_rating=float(np.mean(rating_values)) if rating_values else 3.5,
    )


def _evaluate_model(
    name: str,
    model: Any,
    splits: list[UserSplit],
    dataset: Dataset,
    rating_test: list[RatingSplit],
) -> EvaluationResult:
    users = [split for split in splits if dataset.user_positions.get(split.user_id) is not None]
    if not users:
        return EvaluationResult(
            algo=name,
            n_users=0,
            precision_at_5=0,
            recall_at_5=0,
            ndcg_at_5=0,
            precision_at_10=0,
            recall_at_10=0,
            ndcg_at_10=0,
            map_at_10=0,
            coverage_at_10=0,
            diversity_at_10=0,
            rmse=None,
            mae=None,
            rating_test_count=0,
        )

    lists_at_10: list[list[int]] = []
    by_metric: dict[str, list[float]] = {
        "precision@5": [],
        "recall@5": [],
        "ndcg@5": [],
        "precision@10": [],
        "recall@10": [],
        "ndcg@10": [],
        "map@10": [],
        "diversity@10": [],
    }

    for split in users:
        # exclude everything the user saw in train; relevant items are in test
        recs = model.recommend(split.user_id, k=10, exclude=split.train_course_ids)
        ranked = [item.item_id for item in recs]
        relevant = set(split.relevant)
        lists_at_10.append(ranked)
        by_metric["precision@5"].append(metrics.precision_at_k(ranked, relevant, 5))
        by_metric["recall@5"].append(metrics.recall_at_k(ranked, relevant, 5))
        by_metric["ndcg@5"].append(metrics.ndcg_at_k(ranked, relevant, 5))
        by_metric["precision@10"].append(metrics.precision_at_k(ranked, relevant, 10))
        by_metric["recall@10"].append(metrics.recall_at_k(ranked, relevant, 10))
        by_metric["ndcg@10"].append(metrics.ndcg_at_k(ranked, relevant, 10))
        by_metric["map@10"].append(metrics.average_precision(ranked, relevant, 10))
        by_metric["diversity@10"].append(
            metrics.intra_list_diversity(ranked, dataset.item_positions, dataset.item_features)
        )

    rmse_value: float | None = None
    mae_value: float | None = None
    if name == "mf" and hasattr(model, "predict_rating") and rating_test:
        predictions: list[float] = []
        actuals: list[float] = []
        for row in rating_test:
            if row.user_id in dataset.user_positions and row.course_id in dataset.item_positions:
                predictions.append(float(model.predict_rating(row.user_id, row.course_id)))
                actuals.append(float(row.score))
        if predictions:
            rmse_value = round(metrics.rmse(predictions, actuals), 4)
            mae_value = round(metrics.mae(predictions, actuals), 4)

    return EvaluationResult(
        algo=name,
        n_users=len(users),
        precision_at_5=round(metrics.mean(by_metric["precision@5"]), 4),
        recall_at_5=round(metrics.mean(by_metric["recall@5"]), 4),
        ndcg_at_5=round(metrics.mean(by_metric["ndcg@5"]), 4),
        precision_at_10=round(metrics.mean(by_metric["precision@10"]), 4),
        recall_at_10=round(metrics.mean(by_metric["recall@10"]), 4),
        ndcg_at_10=round(metrics.mean(by_metric["ndcg@10"]), 4),
        map_at_10=round(metrics.mean(by_metric["map@10"]), 4),
        coverage_at_10=round(metrics.coverage(lists_at_10, int(dataset.item_ids.size)), 4),
        diversity_at_10=round(metrics.mean(by_metric["diversity@10"]), 4),
        rmse=rmse_value,
        mae=mae_value,
        rating_test_count=len(rating_test),
    )


def run_evaluation(session: Session) -> EvaluationReport:
    """Exécute l'évaluation réelle sur la base courante et retourne le rapport."""
    settings = get_settings()
    event_rows = _event_rows(session)
    splits = temporal_split(event_rows, min_events=5, train_ratio=0.8)
    rating_rows = _rating_rows(session)
    train_rating_pairs, rating_test = rating_temporal_split(
        rating_rows, min_events=2, train_ratio=0.8
    )

    excluded_pairs = frozenset(
        (split.user_id, course_id) for split in splits for course_id in split.relevant
    )
    train_dataset = _build_training_dataset(
        session,
        excluded_pairs=excluded_pairs,
        excluded_rating_pairs=train_rating_pairs,
    )
    models = fit_models(train_dataset, hybrid_weights=settings.hybrid_weights, seed=settings.seed)

    results = [
        _evaluate_model(name, models[name], splits, train_dataset, rating_test)
        for name in ALGORITHM_NAMES
    ]
    return EvaluationReport(
        generated_at=datetime.now(UTC).isoformat(),
        dataset_fingerprint=train_dataset.fingerprint,
        split={
            "protocol": "temporal per-user 80/20",
            "min_events": 5,
            "eligible_users": len(splits),
            "total_events": len(event_rows),
            "held_out_pairs": len(excluded_pairs),
            "rating_test_rows": len(rating_test),
        },
        results=results,
        notes=[
            "Métriques calculées sur le dernier 20 % chronologique de chaque utilisateur éligible (>= 5 interactions).",
            "Les interactions de test des utilisateurs évalués sont exclues du dataset d'entraînement ; les autres utilisateurs conservent leurs données.",
            "RMSE/MAE sont calculés pour la factorisation matricielle (MF) sur les notes explicites de test.",
            "Coverage@10 et Diversity@10 sont mesurés sur les listes top-10 produites pour les utilisateurs évalués.",
        ],
    )


def write_reports(report: EvaluationReport, output_dir: Path) -> dict[str, Path]:
    """Écrit CSV, JSON et Markdown dans ``output_dir``."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "evaluation.json"
    csv_path = output_dir / "evaluation.csv"
    md_path = output_dir / "evaluation.md"

    payload = asdict(report)
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    fieldnames = list(asdict(report.results[0]).keys()) if report.results else []
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for result in report.results:
            writer.writerow(asdict(result))

    md_path.write_text(_markdown(report), encoding="utf-8")
    return {"json": json_path, "csv": csv_path, "markdown": md_path}


def _markdown(report: EvaluationReport) -> str:
    headers = [
        "Algo",
        "Users",
        "P@5",
        "R@5",
        "NDCG@5",
        "P@10",
        "R@10",
        "NDCG@10",
        "MAP@10",
        "Cov@10",
        "Div@10",
        "RMSE",
        "MAE",
    ]
    lines = [
        "# Évaluation hors ligne — LearnHub",
        "",
        f"Généré le : `{report.generated_at}`  ",
        f"Empreinte dataset (train) : `{report.dataset_fingerprint}`",
        "",
        "## Protocole",
        "",
        f"- Split : {report.split['protocol']} (min {report.split['min_events']} interactions).",
        f"- Utilisateurs évalués : {report.split['eligible_users']} / événements totaux {report.split['total_events']}.",
        f"- Paires pertinentes masquées à l'entraînement : {report.split['held_out_pairs']}.",
        f"- Notes explicites de test : {report.split['rating_test_rows']}.",
        "",
        "## Résultats",
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for result in report.results:
        row = [
            result.algo,
            str(result.n_users),
            f"{result.precision_at_5:.4f}",
            f"{result.recall_at_5:.4f}",
            f"{result.ndcg_at_5:.4f}",
            f"{result.precision_at_10:.4f}",
            f"{result.recall_at_10:.4f}",
            f"{result.ndcg_at_10:.4f}",
            f"{result.map_at_10:.4f}",
            f"{result.coverage_at_10:.4f}",
            f"{result.diversity_at_10:.4f}",
            "" if result.rmse is None else f"{result.rmse:.4f}",
            "" if result.mae is None else f"{result.mae:.4f}",
        ]
        lines.append("| " + " | ".join(row) + " |")

    lines.extend(["", "## Notes", ""])
    lines.extend(f"- {note}" for note in report.notes)
    best = max(report.results, key=lambda item: item.ndcg_at_10, default=None)
    if best is not None:
        lines.extend(
            [
                "",
                "## Lecture rapide",
                "",
                f"- Meilleur NDCG@10 sur cette exécution : **{best.algo}** ({best.ndcg_at_10:.4f}).",
                "- La popularité sert de baseline ; les écarts doivent être interprétés à la lumière de la couverture et de la diversité.",
                "- Les chiffres ci-dessus proviennent d'une exécution réelle sur la base courante, pas d'une estimation manuelle.",
                "",
            ]
        )
    return "\n".join(lines)
