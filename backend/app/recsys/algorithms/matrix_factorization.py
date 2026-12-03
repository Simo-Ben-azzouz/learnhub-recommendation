"""SVD : factorisation matricielle biaisée entraînée par descente de gradient.

Principe
--------
On apprend des facteurs latents ``p_u`` (utilisateurs) et ``q_i`` (cours) ainsi
que des biais ``b_u`` et ``b_i`` pour reconstruire les notes explicites. La
descente de gradient stochastique minimise l'erreur quadratique régularisée.

Formule
-------
``r̂(u, i) = μ + b_u + b_i + p_u · q_i``
``min Σ_{(u,i)} (r(u,i) - r̂(u,i))² + λ(||p_u||² + ||q_i||² + b_u² + b_i²)``

Complexité
----------
Entraînement ``O(epochs · nnz_ratings · k)`` ; recommandation
``O(n_items · k)``.

Limites
-------
N'exploite que les notes explicites (creuses sur le seed) ; les utilisateurs sans
note retombent sur la popularité ; les cours sans note ont des facteurs proches
de zéro (repli popularité pour la similarité). Le modèle est biaisé par le
catalogue réel et ne généralise pas hors des cours vus à l'entraînement.
"""

from __future__ import annotations

import numpy as np

from app.recsys import reasons
from app.recsys.base import FloatArray, Recommender, min_max
from app.recsys.dataset import Dataset


class SVDRecommender(Recommender):
    name = "svd"
    label = "SVD (FunkSVD biaisé)"
    description = (
        "Apprend des facteurs latents par SGD sur les notes explicites et prédit la "
        "note qu'un apprenant donnerait à un cours."
    )
    requires_ratings = True

    def __init__(
        self,
        *,
        factors: int = 32,
        epochs: int = 30,
        learning_rate: float = 0.01,
        regularization: float = 0.05,
        seed: int = 42,
    ) -> None:
        super().__init__()
        self.factors = factors
        self.epochs = epochs
        self.learning_rate = learning_rate
        self.regularization = regularization
        self.seed = seed
        self.user_factors: FloatArray | None = None
        self.item_factors: FloatArray | None = None
        self.user_bias: FloatArray | None = None
        self.item_bias: FloatArray | None = None
        self.global_mean = 0.0
        self.train_rmse = 0.0

    def _fit(self, dataset: Dataset) -> None:
        ratings = dataset.ratings.tocoo()
        rows = np.asarray(ratings.row, dtype=np.int64)
        columns = np.asarray(ratings.col, dtype=np.int64)
        values = np.asarray(ratings.data, dtype=np.float64)

        user_count = int(dataset.user_ids.size)
        item_count = int(dataset.item_ids.size)
        self.global_mean = dataset.global_mean_rating
        rng = np.random.default_rng(self.seed)

        self.user_factors = rng.normal(0.0, 0.1, (user_count, self.factors))
        self.item_factors = rng.normal(0.0, 0.1, (item_count, self.factors))
        self.user_bias = np.zeros(user_count, dtype=np.float64)
        self.item_bias = np.zeros(item_count, dtype=np.float64)

        if values.size == 0:
            self.train_rmse = 0.0
            return

        for epoch in range(self.epochs):
            order = rng.permutation(values.size)
            for index in order:
                user = int(rows[index])
                item = int(columns[index])
                rating = float(values[index])
                prediction = (
                    self.global_mean
                    + self.user_bias[user]
                    + self.item_bias[item]
                    + float(self.user_factors[user] @ self.item_factors[item])
                )
                error = rating - prediction
                self.user_bias[user] += self.learning_rate * (
                    error - self.regularization * self.user_bias[user]
                )
                self.item_bias[item] += self.learning_rate * (
                    error - self.regularization * self.item_bias[item]
                )
                previous_user = self.user_factors[user].copy()
                self.user_factors[user] += self.learning_rate * (
                    error * self.item_factors[item] - self.regularization * previous_user
                )
                self.item_factors[item] += self.learning_rate * (
                    error * previous_user - self.regularization * self.item_factors[item]
                )
            if epoch == self.epochs - 1:
                self.train_rmse = self._rmse(rows, columns, values)

    def _rmse(
        self,
        rows: np.ndarray,
        columns: np.ndarray,
        values: np.ndarray,
    ) -> float:
        predictions = np.asarray(
            [
                self._predict(user, item)
                for user, item in zip(rows.tolist(), columns.tolist(), strict=True)
            ],
            dtype=np.float64,
        )
        return float(np.sqrt(np.mean((values - predictions) ** 2)))

    def _predict(self, user: int, item: int) -> float:
        if (
            self.user_factors is None
            or self.item_factors is None
            or self.user_bias is None
            or self.item_bias is None
        ):
            raise RuntimeError("le modèle doit être entraîné avant utilisation")
        prediction = (
            self.global_mean
            + self.user_bias[user]
            + self.item_bias[item]
            + float(self.user_factors[user] @ self.item_factors[item])
        )
        return float(np.clip(prediction, 1.0, 5.0))

    def predict_rating(self, user_id: int, item_id: int) -> float:
        """Retourne une note estimée dans [1, 5] (moyenne globale hors dataset)."""
        dataset = self._require_dataset()
        user_position = dataset.user_positions.get(user_id)
        item_position = dataset.item_positions.get(item_id)
        if user_position is None or item_position is None:
            return float(np.clip(self.global_mean, 1.0, 5.0))
        if not dataset.has_ratings(user_id):
            return float(np.clip(self.global_mean, 1.0, 5.0))
        return self._predict(user_position, item_position)

    def _raw_scores(self, user_id: int) -> FloatArray:
        if (
            self.user_factors is None
            or self.item_factors is None
            or self.user_bias is None
            or self.item_bias is None
        ):
            raise RuntimeError("le modèle doit être entraîné avant utilisation")
        dataset = self._require_dataset()
        position = dataset.user_positions[user_id]
        if not dataset.has_ratings(user_id):
            return self._cold_scores(user_id)
        scores = (
            self.global_mean
            + self.user_bias[position]
            + self.item_bias
            + self.item_factors @ self.user_factors[position]
        )
        return np.clip(np.asarray(scores, dtype=np.float64), 1.0, 5.0)

    def _similar_scores(self, item_id: int) -> FloatArray:
        if self.item_factors is None:
            raise RuntimeError("le modèle doit être entraîné avant utilisation")
        dataset = self._require_dataset()
        position = dataset.item_positions[item_id]
        vector = self.item_factors[position]
        norms = np.linalg.norm(self.item_factors, axis=1) * float(np.linalg.norm(vector))
        norms[norms == 0] = 1.0
        scores = (self.item_factors @ vector) / norms
        return min_max(np.asarray(scores, dtype=np.float64))

    def _reason(self, user_id: int, item_id: int, score: float) -> tuple[str, str]:
        dataset = self._require_dataset()
        if dataset.has_ratings(user_id):
            return reasons.predicted_rating(score)
        return super()._reason(user_id, item_id, score)
