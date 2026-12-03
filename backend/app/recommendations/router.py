"""Endpoints de recommandation."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentUser, DbDep
from app.catalog.service import get_course
from app.recommendations.schemas import RecommendationResponse, SimilarResponse
from app.recommendations.service import recommend_for_user, similar_for_course

router = APIRouter(tags=["recommandations"])

AlgoName = Literal["content", "tfidf", "embeddings", "item_cf", "svd", "hybrid", "popularity"]
ContextName = Literal["home", "dashboard"]


@router.get(
    "/recommendations",
    response_model=RecommendationResponse,
    summary="Recommandations personnalisées",
)
def recommendations(
    user: CurrentUser,
    db: DbDep,
    algo: Annotated[AlgoName, Query(description="Algorithme à utiliser")] = "hybrid",
    limit: Annotated[int, Query(ge=1, le=30, description="Nombre de cours")] = 10,
    context: Annotated[ContextName, Query(description="Contexte d'affichage")] = "home",
) -> RecommendationResponse:
    return recommend_for_user(db, user, algo=algo, limit=limit, context=context)


@router.get(
    "/courses/{slug}/similar",
    response_model=SimilarResponse,
    summary="Cours similaires à un cours",
)
def similar_courses(
    slug: str,
    db: DbDep,
    algo: Annotated[AlgoName, Query(description="Algorithme à utiliser")] = "content",
    limit: Annotated[int, Query(ge=1, le=12, description="Nombre de cours")] = 6,
) -> SimilarResponse:
    course = get_course(db, slug)
    return similar_for_course(db, course, algo=algo, limit=limit)
