from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_hybrid_weights_must_sum_to_one() -> None:
    with pytest.raises(ValidationError):
        Settings(
            hybrid_weights={
                "content": 0.5,
                "tfidf": 0.5,
                "embeddings": 0.5,
                "item_cf": 0.5,
                "svd": 0.5,
            }
        )


def test_hybrid_weights_require_all_algorithms() -> None:
    with pytest.raises(ValidationError):
        Settings(hybrid_weights={"content": 1.0})


def test_hybrid_weights_reject_negative_values() -> None:
    with pytest.raises(ValidationError):
        Settings(
            hybrid_weights={
                "content": 1.2,
                "tfidf": -0.2,
                "embeddings": 0.0,
                "item_cf": 0.0,
                "svd": 0.0,
            }
        )


def test_default_weights_are_valid() -> None:
    settings = Settings()
    assert sum(settings.hybrid_weights.values()) == pytest.approx(1.0)
