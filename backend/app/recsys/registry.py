"""Registre des six algorithmes exposés et de la baseline de popularité."""

from __future__ import annotations

import inspect
from dataclasses import asdict, dataclass, field
from types import ModuleType
from typing import Any

from app.recsys.algorithms import (
    content,
    embeddings,
    hybrid,
    item_cf,
    matrix_factorization,
    popularity,
    tfidf,
)
from app.recsys.algorithms.content import ContentBasedRecommender
from app.recsys.algorithms.embeddings import EmbeddingRecommender
from app.recsys.algorithms.hybrid import COMPONENT_NAMES, HybridRecommender
from app.recsys.algorithms.item_cf import ItemCFRecommender
from app.recsys.algorithms.matrix_factorization import SVDRecommender
from app.recsys.algorithms.popularity import PopularityRecommender
from app.recsys.algorithms.tfidf import TfIdfRecommender
from app.recsys.base import Recommender
from app.recsys.dataset import Dataset


@dataclass(frozen=True, slots=True)
class AlgorithmInfo:
    """Métadonnées pédagogiques et techniques d'un algorithme."""

    name: str
    label: str
    description: str
    family: str
    requires_ratings: bool
    baseline: bool
    formula: str
    steps: tuple[str, ...]
    complexity: str
    limits: str
    params: dict[str, Any] = field(default_factory=dict)


ALGORITHM_INFO: tuple[AlgorithmInfo, ...] = (
    AlgorithmInfo(
        name="content",
        label=ContentBasedRecommender.label,
        description=ContentBasedRecommender.description,
        family="Contenu",
        requires_ratings=False,
        baseline=False,
        formula="profil(u) = normalise(Σ w(u,i)·x_i) ; score(u,j) = cos(profil(u), x_j)",
        steps=(
            "Encoder chaque cours en attributs catégoriels pondérés (catégorie, niveau, langue, durée, note).",
            "Agréger les vecteurs des cours suivis par l'apprenant en un profil normalisé.",
            "Classer les cours non vus par similarité cosinus avec ce profil.",
            "Booster les catégories déclarées à l'onboarding et retomber sur la popularité sans historique.",
        ),
        complexity="Entraînement O(n_items·d) ; recommandation O(n_items·d), d ≈ 30.",
        limits=(
            "Ignore le texte des descriptions et les comportements collectifs ; "
            "deux cours d'une même catégorie mais de sujets différents restent proches."
        ),
        params={"poids_categorie": 1.0, "poids_niveau": 0.6, "poids_langue": 0.3},
    ),
    AlgorithmInfo(
        name="tfidf",
        label=TfIdfRecommender.label,
        description=TfIdfRecommender.description,
        family="Contenu",
        requires_ratings=False,
        baseline=False,
        formula="tfidf(t,d) = (1+log tf)·log(N/df) ; score(u,j) = cos(profil_tfidf(u), x_j)",
        steps=(
            "Vectoriser titre, catégorie et description en TF-IDF de mots et bigrammes.",
            "Normaliser L2 chaque vecteur de cours.",
            "Additionner les vecteurs des cours consultés, pondérés par les interactions.",
            "Classer les cours non vus par cosinus, avec repli popularité si le profil est vide.",
        ),
        complexity="Entraînement O(nnz·V) ; recommandation O(n_items·V), V ≤ 2 000 termes.",
        limits=(
            "Strictement lexical : les synonymes et reformulations échappent au modèle ; "
            "le vocabulaire est figé à l'entraînement."
        ),
        params={"ngram_range": "1-2", "max_features": 2_000, "sublinear_tf": True},
    ),
    AlgorithmInfo(
        name="embeddings",
        label=EmbeddingRecommender.label,
        description=EmbeddingRecommender.description,
        family="Contenu",
        requires_ratings=False,
        baseline=False,
        formula="E = SVD(TF-IDF_char) ; score(u,j) = cos(Σ w(u,i)·e_i, e_j)",
        steps=(
            "Vectoriser les textes en TF-IDF de caractères 3-5 pour capter les sous-mots.",
            "Réduire la dimension à 96 par SVD tronquée (seed fixe).",
            "Normaliser L2 les vecteurs denses obtenus.",
            "Comparer le profil dense de l'apprenant aux cours par produit scalaire.",
        ),
        complexity="Entraînement O(nnz·k) ; recommandation O(n_items·k), k = 96.",
        limits=(
            "Sémantique latente apprise sur le seul catalogue, sans connaissance externe ; "
            "les cours très rares restent mal représentés."
        ),
        params={"dimensions": 96, "char_ngrams": "3-5", "max_features": 20_000},
    ),
    AlgorithmInfo(
        name="item_cf",
        label=ItemCFRecommender.label,
        description=ItemCFRecommender.description,
        family="Collaboratif",
        requires_ratings=False,
        baseline=False,
        formula="sim(i,j) = cos(x_i, x_j) ; score(u,j) = Σ_i w(u,i)·sim(i,j)",
        steps=(
            "Construire la matrice apprenants x cours à partir des interactions pondérées.",
            "Calculer la similarité cosinus entre colonnes (cours).",
            "Agréger les similarités des cours de l'historique de l'apprenant.",
            "Classer les cours non vus, avec repli catégorie/popularité si aucun voisin.",
        ),
        complexity="Entraînement O(n_items²·n_users) ; recommandation O(nnz(u)·n_items).",
        limits=(
            "Sensible à la popularité et aux cours froids ; la matrice devient coûteuse "
            "au-delà de quelques dizaines de milliers de cours."
        ),
        params={"similarity": "cosine", "aggregation": "weighted_sum"},
    ),
    AlgorithmInfo(
        name="svd",
        label=SVDRecommender.label,
        description=SVDRecommender.description,
        family="Latent",
        requires_ratings=True,
        baseline=False,
        formula="r̂(u,i) = μ + b_u + b_i + p_u·q_i",
        steps=(
            "Initialiser les facteurs latents et les biais (seed fixe).",
            "Minimiser l'erreur quadratique régularisée par SGD sur les notes explicites.",
            "Prédire les notes manquantes pour classer les cours non vus.",
            "Retomber sur la popularité pour les apprenants sans note.",
        ),
        complexity="Entraînement O(epochs·nnz_ratings·f) ; recommandation O(n_items·f), f = 32.",
        limits=(
            "Dépend des notes explicites, rares sur un catalogue jeune ; "
            "les cours sans note ont des facteurs proches de zéro."
        ),
        params={
            "factors": 32,
            "epochs": 30,
            "learning_rate": 0.01,
            "regularization": 0.05,
        },
    ),
    AlgorithmInfo(
        name="hybrid",
        label=HybridRecommender.label,
        description=HybridRecommender.description,
        family="Hybride",
        requires_ratings=False,
        baseline=False,
        formula="score(u,i) = Σ_c w_c·minmax(score_c(u,i)), Σ w_c = 1",
        steps=(
            "Entraîner les cinq composants sur le même instantané de données.",
            "Normaliser chaque vecteur de scores en [0, 1].",
            "Combiner les scores avec les poids configurés.",
            "Classer les cours non vus et expliquer la recommandation.",
        ),
        complexity="Entraînement = somme des composants ; recommandation O(5·n_items).",
        limits=(
            "Poids statiques non appris ; un composant défaillant dégrade l'ensemble ; "
            "les scores normalisés ne sont pas comparables entre apprenants."
        ),
        params={"components": list(COMPONENT_NAMES)},
    ),
    AlgorithmInfo(
        name="popularity",
        label=PopularityRecommender.label,
        description=PopularityRecommender.description,
        family="Référence",
        requires_ratings=False,
        baseline=True,
        formula="score(i) = normalise(Σ_u log1p(poids(u,i)))",
        steps=(
            "Agréger les interactions pondérées par type (vue, inscription, complétion, note).",
            "Appliquer log1p puis normaliser par le maximum.",
            "Classer les cours par score décroissant.",
            "Servir de baseline et de repli de démarrage à froid.",
        ),
        complexity="Entraînement O(nnz) ; recommandation O(n_items log n_items).",
        limits=(
            "Aucune personnalisation, effet riche-get-riche, les cours froids ne remontent jamais."
        ),
        params={},
    ),
)

ALGORITHM_NAMES: tuple[str, ...] = tuple(info.name for info in ALGORITHM_INFO)
ALGORITHM_BY_NAME: dict[str, AlgorithmInfo] = {info.name: info for info in ALGORITHM_INFO}
ALGORITHM_SOURCES: dict[str, ModuleType] = {
    "content": content,
    "tfidf": tfidf,
    "embeddings": embeddings,
    "item_cf": item_cf,
    "svd": matrix_factorization,
    "hybrid": hybrid,
    "popularity": popularity,
}


def algorithm_catalog() -> list[dict[str, object]]:
    """Retourne les métadonnées sérialisables des algorithmes."""
    return [asdict(info) for info in ALGORITHM_INFO]


def algorithm_source(name: str) -> str:
    """Retourne le code source du module d'un algorithme (liste blanche stricte)."""
    module = ALGORITHM_SOURCES.get(name)
    if module is None:
        raise KeyError(name)
    return inspect.getsource(module)


def fit_models(
    dataset: Dataset,
    *,
    hybrid_weights: dict[str, float],
    seed: int = 42,
) -> dict[str, Recommender]:
    """Entraîne les six modèles et la baseline, puis retourne le registre nom → modèle."""
    components: dict[str, Recommender] = {
        "content": ContentBasedRecommender(),
        "tfidf": TfIdfRecommender(),
        "embeddings": EmbeddingRecommender(seed=seed),
        "item_cf": ItemCFRecommender(),
        "svd": SVDRecommender(seed=seed),
    }
    for component in components.values():
        component.fit(dataset)

    models: dict[str, Recommender] = {
        "popularity": PopularityRecommender().fit(dataset),
        **components,
    }
    if set(components) != set(COMPONENT_NAMES):
        raise RuntimeError("le registre des composants hybrides est incohérent")

    hybrid_model = HybridRecommender(components=components, weights=hybrid_weights)
    hybrid_model.fit(dataset)
    models["hybrid"] = hybrid_model
    return models
