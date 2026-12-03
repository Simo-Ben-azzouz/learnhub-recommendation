"""Formulation centralisée des raisons de recommandation (français).

Chaque fonction retourne ``(reason_code, reason)``. Les codes sont stables et
consommés par le frontend ; les textes sont destinés à l'interface apprenant.
"""

from __future__ import annotations


def cold_start() -> tuple[str, str]:
    return (
        "cold_start",
        "Cours populaire — recommandation de démarrage pour découvrir la plateforme.",
    )


def popular() -> tuple[str, str]:
    return ("popular", "Très suivi par les apprenants de LearnHub.")


def interest_match(category_name: str) -> tuple[str, str]:
    return (
        "interest_match",
        f"Correspond à votre intérêt pour la catégorie {category_name}.",
    )


def similar_content(category_name: str) -> tuple[str, str]:
    return (
        "similar_content",
        f"Proche des cours que vous avez suivis en {category_name}.",
    )


def similar_to_history(anchor_title: str) -> tuple[str, str]:
    return (
        "similar_to_history",
        f"Les apprenants qui ont suivi « {anchor_title} » ont aussi suivi ce cours.",
    )


def similar_learners() -> tuple[str, str]:
    return (
        "similar_learners",
        "Suivi par des apprenants aux goûts proches des vôtres.",
    )


def predicted_rating(score: float) -> tuple[str, str]:
    return (
        "predicted_rating",
        f"Note estimée à {score:.1f}/5 d'après vos évaluations.",
    )


def hybrid() -> tuple[str, str]:
    return (
        "hybrid",
        "Recommandation hybride : contenu, popularité et comportements similaires.",
    )


def similar_to_course(source_title: str) -> tuple[str, str]:
    return (
        "similar_course",
        f"Proche de « {source_title} » par son contenu et son audience.",
    )


def semantic_similarity(category_name: str) -> tuple[str, str]:
    return (
        "semantic_similarity",
        f"Proche sémantiquement de vos cours en {category_name}, même avec d'autres mots.",
    )


def textual_similarity(category_name: str) -> tuple[str, str]:
    return (
        "textual_similarity",
        f"Titre et description proches de vos cours en {category_name}.",
    )
