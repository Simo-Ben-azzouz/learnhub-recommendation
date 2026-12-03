"""Jeu de données numpy consommé par les algorithmes de recommandation.

Ce module est **pur** : il ne dépend ni de FastAPI, ni de SQLAlchemy, ni d'un modèle
ORM. L'adaptateur `app.recommendations.dataset` construit cette structure à partir de
PostgreSQL ; les algorithmes ne voient que des tableaux et des dictionnaires Python.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray
from scipy import sparse

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]


def _hash_sparse(digest: hashlib._Hash, matrix: sparse.csr_matrix) -> None:
    digest.update(np.asarray(matrix.indptr, dtype=np.int64).tobytes())
    digest.update(np.asarray(matrix.indices, dtype=np.int64).tobytes())
    digest.update(np.asarray(matrix.data, dtype=np.float64).tobytes())
    digest.update(np.asarray(matrix.shape, dtype=np.int64).tobytes())


@dataclass(slots=True)
class Dataset:
    """Instantané immuable des interactions utilisé pour entraîner les modèles.

    Attributs
    ---------
    user_ids, item_ids
        Identifiants triés et uniques (utilisateurs, cours). Les positions dans les
        matrices correspondent à l'ordre de ces tableaux.
    interactions
        Matrice creuse ``users x items`` de poids implicites (vues, inscriptions,
        complétions, notes). Les poids sont déjà transformés en log1p.
    ratings
        Matrice creuse ``users x items`` des notes explicites 1..5 (0 = absent).
    item_text_features
        Matrice creuse ``items x termes`` TF-IDF, lignes normalisées L2.
    item_categorical_features
        Matrice creuse ``items x attributs`` (catégorie, niveau, langue, durée,
        palier de note), lignes normalisées L2.
    item_embeddings
        Matrice dense ``items x dimensions`` issue de la SVD du TF-IDF de sous-mots.
    item_categories
        Catégorie (identifiant entier) de chaque cours.
    item_titles, category_names
        Libellés utilisés uniquement pour formuler les raisons en français.
    user_interests
        Catégories choisies à l'onboarding, par identifiant utilisateur.
    global_mean_rating
        Moyenne globale des notes explicites (biais de la factorisation).
    """

    user_ids: IntArray
    item_ids: IntArray
    interactions: sparse.csr_matrix
    ratings: sparse.csr_matrix
    item_text_features: sparse.csr_matrix
    item_categorical_features: sparse.csr_matrix
    item_embeddings: NDArray[np.float64]
    item_categories: IntArray
    item_titles: list[str]
    category_names: dict[int, str]
    user_interests: dict[int, frozenset[int]]
    global_mean_rating: float
    fingerprint: str = ""
    user_positions: dict[int, int] = field(init=False)
    item_positions: dict[int, int] = field(init=False)
    seen_items: dict[int, frozenset[int]] = field(init=False)
    has_history: NDArray[np.bool_] = field(init=False)

    def __post_init__(self) -> None:
        user_count = int(self.user_ids.size)
        item_count = int(self.item_ids.size)
        if self.interactions.shape != (user_count, item_count):
            raise ValueError("interactions doit avoir la forme (users, items)")
        if self.ratings.shape != (user_count, item_count):
            raise ValueError("ratings doit avoir la forme (users, items)")
        if self.item_text_features.shape[0] != item_count:
            raise ValueError("item_text_features doit contenir une ligne par cours")
        if self.item_categorical_features.shape[0] != item_count:
            raise ValueError("item_categorical_features doit contenir une ligne par cours")
        if self.item_embeddings.shape[0] != item_count:
            raise ValueError("item_embeddings doit contenir une ligne par cours")
        if self.item_categories.size != item_count:
            raise ValueError("item_categories doit contenir une entrée par cours")
        if len(self.item_titles) != item_count:
            raise ValueError("item_titles doit contenir un titre par cours")
        if not np.all(np.diff(self.user_ids) > 0):
            raise ValueError("user_ids doit être trié et unique")
        if not np.all(np.diff(self.item_ids) > 0):
            raise ValueError("item_ids doit être trié et unique")

        self.user_positions = {int(uid): pos for pos, uid in enumerate(self.user_ids)}
        self.item_positions = {int(iid): pos for pos, iid in enumerate(self.item_ids)}
        self.has_history = np.asarray(np.diff(self.interactions.indptr) > 0, dtype=np.bool_)

        seen: dict[int, frozenset[int]] = {}
        for pos, user_id in enumerate(self.user_ids):
            start = int(self.interactions.indptr[pos])
            end = int(self.interactions.indptr[pos + 1])
            seen[int(user_id)] = frozenset(
                int(self.item_ids[index]) for index in self.interactions.indices[start:end]
            )
        self.seen_items = seen

        if not self.fingerprint:
            self.fingerprint = self._compute_fingerprint()

    def _compute_fingerprint(self) -> str:
        digest = hashlib.sha256()
        digest.update(np.asarray(self.user_ids, dtype=np.int64).tobytes())
        digest.update(np.asarray(self.item_ids, dtype=np.int64).tobytes())
        _hash_sparse(digest, self.interactions)
        _hash_sparse(digest, self.ratings)
        _hash_sparse(digest, self.item_text_features)
        _hash_sparse(digest, self.item_categorical_features)
        digest.update(np.asarray(self.item_embeddings, dtype=np.float64).tobytes())
        digest.update(np.asarray(self.item_categories, dtype=np.int64).tobytes())
        digest.update(np.asarray([self.global_mean_rating], dtype=np.float64).tobytes())
        return digest.hexdigest()[:16]

    def has_interactions(self, user_id: int) -> bool:
        """Indique si l'utilisateur possède au moins une interaction dans l'instantané."""
        position = self.user_positions.get(user_id)
        return position is not None and bool(self.has_history[position])

    def history_positions(self, user_id: int) -> list[int]:
        """Positions (dans ``item_ids``) des cours déjà vus par l'utilisateur."""
        position = self.user_positions.get(user_id)
        if position is None:
            return []
        start = int(self.interactions.indptr[position])
        end = int(self.interactions.indptr[position + 1])
        return [int(index) for index in self.interactions.indices[start:end]]

    def has_ratings(self, user_id: int) -> bool:
        """Indique si l'utilisateur a laissé au moins une note explicite."""
        position = self.user_positions.get(user_id)
        if position is None:
            return False
        start = int(self.ratings.indptr[position])
        end = int(self.ratings.indptr[position + 1])
        return end > start
