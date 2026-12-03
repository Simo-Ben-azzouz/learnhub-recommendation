"""Construction des vecteurs de contenu (TF-IDF) des cours."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer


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
