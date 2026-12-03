"""Point d'entrée unique des métadonnées SQLAlchemy (utilisé par Alembic)."""

from app.auth.models import User, UserInterest
from app.catalog.models import Category, Course, Lesson
from app.learning.models import (
    Enrollment,
    Interaction,
    LessonCompletion,
    Rating,
    RecommendationCache,
    TrainingRun,
)

__all__ = [
    "Category",
    "Course",
    "Enrollment",
    "Interaction",
    "Lesson",
    "LessonCompletion",
    "Rating",
    "RecommendationCache",
    "TrainingRun",
    "User",
    "UserInterest",
]
