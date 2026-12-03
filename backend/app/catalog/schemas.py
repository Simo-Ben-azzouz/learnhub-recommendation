from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CategoryBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    color: str


class CategoryOut(CategoryBrief):
    course_count: int


class CourseSummary(BaseModel):
    id: int
    slug: str
    title: str
    summary: str
    category: CategoryBrief
    level: str
    language: str
    duration_minutes: int
    instructor: str
    rating_avg: float
    rating_count: int
    enrollment_count: int
    published_at: datetime
    cover_url: str


class LessonOut(BaseModel):
    id: int
    position: int
    title: str
    summary: str
    duration_minutes: int
    completed: bool


class EnrollmentState(BaseModel):
    enrolled: bool
    enrolled_at: datetime | None
    completed_at: datetime | None
    completed_lessons: int
    total_lessons: int
    progress_percent: float
    last_lesson_id: int | None


class CourseDetail(CourseSummary):
    description: str
    lessons: list[LessonOut]
    enrollment: EnrollmentState | None


class ReviewOut(BaseModel):
    id: int
    user_name: str
    score: int
    comment: str
    created_at: datetime
