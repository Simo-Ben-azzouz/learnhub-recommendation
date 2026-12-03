"""Schémas de l'API de recommandation."""

from __future__ import annotations

from pydantic import BaseModel

from app.catalog.schemas import CourseSummary


class RecommendedCourse(BaseModel):
    course: CourseSummary
    score: float
    reason_code: str
    reason: str
    source_algo: str
    model_version: str


class RecommendationResponse(BaseModel):
    algo: str
    model_version: str
    cached: bool
    items: list[RecommendedCourse]


class SimilarResponse(BaseModel):
    algo: str
    model_version: str
    cached: bool
    items: list[RecommendedCourse]
