"""Tests des métriques et du split d'évaluation (purs, sans base)."""

from __future__ import annotations

from pathlib import Path

from app.recommendations.evaluation import EvaluationReport, EvaluationResult, write_reports
from app.recsys import metrics
from app.recsys.split import rating_temporal_split, temporal_split


def test_temporal_split_is_chronological_and_filters_short_users() -> None:
    events = [
        (1, 10, 1.0),
        (1, 11, 2.0),
        (1, 12, 3.0),
        (1, 13, 4.0),
        (1, 14, 5.0),
        (2, 20, 1.0),
        (2, 21, 2.0),  # too short
    ]
    splits = temporal_split(events, min_events=5, train_ratio=0.8)
    assert [split.user_id for split in splits] == [1]
    split = splits[0]
    assert split.train_course_ids == frozenset({10, 11, 12, 13})
    assert split.relevant == frozenset({14})


def test_ranking_metrics() -> None:
    ranked = [1, 2, 3, 4, 5]
    relevant = {2, 5, 9}
    assert metrics.precision_at_k(ranked, relevant, 5) == 2 / 5
    assert metrics.recall_at_k(ranked, relevant, 5) == 2 / 3
    assert metrics.ndcg_at_k([2, 5, 9], relevant, 3) == 1.0
    assert 0.0 < metrics.ndcg_at_k([2, 1, 5], relevant, 3) < 1.0
    assert metrics.average_precision([2, 1, 5], relevant, 10) > 0
    assert metrics.coverage([[1, 2], [2, 3]], 5) == 0.6


def test_rating_metrics() -> None:
    assert metrics.rmse([3.0, 4.0], [3.0, 5.0]) == 0.5**0.5
    assert metrics.mae([3.0, 4.0], [3.0, 5.0]) == 0.5


def test_rating_temporal_split() -> None:
    train_pairs, test_rows = rating_temporal_split(
        [(1, 10, 5.0, 1.0), (1, 11, 4.0, 2.0), (1, 12, 3.0, 3.0)],
        min_events=2,
        train_ratio=0.67,
    )
    assert (1, 10) in train_pairs
    assert test_rows and test_rows[-1].course_id in {11, 12}


def test_write_reports(tmp_path: Path) -> None:
    report = EvaluationReport(
        generated_at="2026-11-09T00:00:00+00:00",
        dataset_fingerprint="abc123",
        split={
            "protocol": "temporal per-user 80/20",
            "min_events": 5,
            "eligible_users": 10,
            "total_events": 100,
            "held_out_pairs": 20,
            "rating_test_rows": 5,
        },
        results=[
            EvaluationResult(
                algo="svd",
                n_users=10,
                precision_at_5=0.1,
                recall_at_5=0.2,
                ndcg_at_5=0.3,
                precision_at_10=0.1,
                recall_at_10=0.2,
                ndcg_at_10=0.3,
                map_at_10=0.25,
                coverage_at_10=0.5,
                diversity_at_10=0.6,
                rmse=0.9,
                mae=0.7,
                rating_test_count=5,
            )
        ],
        notes=["note"],
    )
    paths = write_reports(report, tmp_path)
    assert paths["csv"].exists()
    assert "NDCG@10" in paths["markdown"].read_text(encoding="utf-8")
    assert paths["json"].exists()
