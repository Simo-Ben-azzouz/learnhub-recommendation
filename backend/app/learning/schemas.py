from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.catalog.schemas import CourseSummary


class EnrollmentOut(BaseModel):
    course: CourseSummary
    enrolled_at: datetime
    completed_at: datetime | None
    completed_lessons: int
    total_lessons: int
    progress_percent: float
    last_lesson_id: int | None


class LessonCompleteOut(BaseModel):
    lesson_id: int
    completed_at: datetime
    already_completed: bool
    completed_lessons: int
    total_lessons: int
    progress_percent: float
    course_completed: bool


class RatingRequest(BaseModel):
    score: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)

    @field_validator("comment")
    @classmethod
    def _clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None


class RatingOut(BaseModel):
    id: int
    score: int
    comment: str | None
    created_at: datetime
    updated_at: datetime
    created: bool
    course_rating_avg: float
    course_rating_count: int


class ViewOut(BaseModel):
    recorded: bool
