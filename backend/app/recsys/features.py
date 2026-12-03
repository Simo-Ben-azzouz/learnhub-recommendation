"""Représentations des cours utilisées par les algorithmes.

Trois familles complémentaires sont construites une fois, hors du chemin HTTP :

* **catégorielle** — catégorie, niveau, langue, durée et palier de note ;
* **textuelle** — TF-IDF de mots et bigrammes sur titre, catégorie et description ;
* **dense** — embeddings latents obtenus par SVD sur un TF-IDF de sous-mots.

Les fonctions sont pures : elles ne dépendent ni de la base, ni de FastAPI.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

from app.recsys.dataset import FloatArray

LEVELS = ("debutant", "intermediaire", "avance")
LANGUAGES = ("fr", "en")


def _one_hot(values: Sequence[int], size: int) -> sparse.csr_matrix:
    rows = np.arange(len(values), dtype=np.int64)
    columns = np.asarray(values, dtype=np.int64)
    data = np.ones(len(values), dtype=np.float64)
    return sparse.csr_matrix((data, (rows, columns)), shape=(len(values), size))


def _row_normalize(matrix: sparse.csr_matrix) -> sparse.csr_matrix:
    norms = np.sqrt(np.asarray(matrix.multiply(matrix).sum(axis=1)).ravel())
    norms[norms == 0] = 1.0
    return sparse.csr_matrix(matrix.multiply(1.0 / norms[:, None]).astype(np.float32))


def build_item_features(texts: Sequence[str], *, max_features: int = 2_000) -> sparse.csr_matrix:
    """Vectorise les descriptions de cours en TF-IDF normalisé L2.

    Le vocabulaire est appris sur le catalogue complet. Les documents vides sont
    remplacés par un jeton neutre afin que la matrice reste constructible.
    """
    if not texts:
        raise ValueError("au moins un document est requis pour construire les features")

    documents = [text.strip() or "cours" for text in texts]
    vectorizer = TfidfVectorizer(
        strip_accents="unicode",
        lowercase=True,
        ngram_range=(1, 2),
        min_df=1,
        max_features=max_features,
        sublinear_tf=True,
        norm="l2",
    )
    matrix = vectorizer.fit_transform(documents)
    return sparse.csr_matrix(matrix.astype(np.float32))


def build_categorical_features(
    categories: Sequence[int],
    levels: Sequence[str],
    languages: Sequence[str],
    durations: Sequence[int],
    ratings: Sequence[float],
) -> sparse.csr_matrix:
    """Construit une matrice multi-hot pondérée à partir des attributs du cours.

    Chaque bloc est pondéré pour que la catégorie domine, sans écraser le niveau,
    la langue, la durée et la qualité perçue. Les lignes sont ensuite normalisées
    L2 afin que le cosinus reste comparable d'un cours à l'autre.
    """
    if not (len(categories) == len(levels) == len(languages) == len(durations) == len(ratings)):
        raise ValueError("les attributs catégoriels doivent avoir la même longueur")
    if not categories:
        raise ValueError("au moins un cours est requis")

    category_values = [int(value) for value in categories]
    category_size = max(category_values, default=0) + 1
    level_index = {name: position for position, name in enumerate(LEVELS)}
    language_index = {name: position for position, name in enumerate(LANGUAGES)}

    level_values = [level_index.get(str(value), len(LEVELS)) for value in levels]
    language_values = [language_index.get(str(value), len(LANGUAGES)) for value in languages]
    duration_values = [
        0 if value <= 120 else 1 if value <= 300 else 2 if value <= 600 else 3
        for value in durations
    ]
    rating_values = [
        0 if value <= 0 else 1 if value < 3.5 else 2 if value < 4.5 else 3 for value in ratings
    ]

    blocks = (
        (_one_hot(category_values, category_size), 1.0),
        (_one_hot(level_values, len(LEVELS) + 1), 0.6),
        (_one_hot(language_values, len(LANGUAGES) + 1), 0.3),
        (_one_hot(duration_values, 4), 0.4),
        (_one_hot(rating_values, 4), 0.3),
    )
    return _row_normalize(sparse.hstack([matrix * weight for matrix, weight in blocks]).tocsr())


def build_embeddings(
    texts: Sequence[str],
    *,
    dimensions: int = 96,
    max_features: int = 20_000,
    seed: int = 42,
) -> NDArray[np.float64]:
    """Calcule des embeddings denses par SVD d'un TF-IDF de sous-mots.

    Les caractères 3-5 capturent la morphologie et les variantes lexicales, que
    le TF-IDF de mots ignore. La SVD projette ces vecteurs creux dans un espace
    latent compact, puis chaque ligne est normalisée L2 pour un cosinus direct.

    Un catalogue trop petit pour la dimension demandée est automatiquement réduit.
    """
    if not texts:
        raise ValueError("au moins un document est requis pour construire les embeddings")

    documents = [text.strip() or "cours" for text in texts]
    vectorizer = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        min_df=1 if len(documents) < 50 else 2,
        max_features=max_features,
        sublinear_tf=True,
        strip_accents="unicode",
        lowercase=True,
        norm="l2",
    )
    matrix = vectorizer.fit_transform(documents)
    components = max(1, min(dimensions, matrix.shape[0] - 1, matrix.shape[1] - 1))
    if components < 1:
        return np.zeros((len(documents), 1), dtype=np.float64)

    projected = TruncatedSVD(n_components=components, random_state=seed).fit_transform(matrix)
    vectors = np.asarray(projected, dtype=np.float64)
    norms = np.linalg.norm(vectors, axis=1)
    norms[norms == 0] = 1.0
    return vectors / norms[:, None]


def embedding_similarity(
    embeddings: NDArray[np.float64],
    profile: FloatArray,
) -> FloatArray:
    """Similarité cosinus entre un profil dense et chaque cours."""
    if profile.size != embeddings.shape[1]:
        raise ValueError("le profil et les embeddings n'ont pas la même dimension")
    norm = float(np.linalg.norm(profile))
    if norm == 0.0:
        return np.zeros(embeddings.shape[0], dtype=np.float64)
    return np.asarray(embeddings @ (profile / norm), dtype=np.float64)
