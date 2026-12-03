from __future__ import annotations

import textwrap
from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.auth.models import User
from app.catalog.models import Category, Course
from app.catalog.schemas import CategoryBrief, CategoryOut, CourseSummary
from app.core.errors import api_error
from app.learning.models import Rating


def escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def course_summary(course: Course) -> CourseSummary:
    description = " ".join(course.description.split())
    return CourseSummary(
        id=course.id,
        slug=course.slug,
        title=course.title,
        summary=textwrap.shorten(description, width=180, placeholder="…"),
        category=CategoryBrief.model_validate(course.category),
        level=course.level,
        language=course.language,
        duration_minutes=course.duration_minutes,
        instructor=course.instructor,
        rating_avg=round(course.rating_avg, 2),
        rating_count=course.rating_count,
        enrollment_count=course.enrollment_count,
        published_at=course.published_at,
        cover_url=f"/api/v1/covers/{course.slug}.svg",
    )


def get_course(db: Session, slug: str) -> Course:
    course = db.scalar(
        select(Course)
        .options(joinedload(Course.category), selectinload(Course.lessons))
        .where(Course.slug == slug)
    )
    if course is None:
        raise api_error(404, "course_not_found", "Cours introuvable.")
    return course


def list_categories(db: Session) -> list[CategoryOut]:
    rows = db.execute(
        select(Category, func.count(Course.id))
        .outerjoin(Course, Course.category_id == Category.id)
        .group_by(Category.id)
        .order_by(Category.name)
    ).all()
    return [
        CategoryOut(
            id=category.id,
            slug=category.slug,
            name=category.name,
            color=category.color,
            course_count=count,
        )
        for category, count in rows
    ]


def _ordering(sort: str, query: str | None) -> list[Any]:
    if sort == "rating":
        return [Course.rating_avg.desc(), Course.rating_count.desc(), Course.id]
    if sort == "newest":
        return [Course.published_at.desc(), Course.id]
    if sort == "duration":
        return [Course.duration_minutes.asc(), Course.id]
    if sort == "relevance" and query:
        prefix = f"{escape_like(query)}%"
        return [
            case((Course.title.ilike(prefix, escape="\\"), 0), else_=1),
            Course.enrollment_count.desc(),
            Course.id,
        ]
    return [Course.enrollment_count.desc(), Course.rating_avg.desc(), Course.id]


def search_courses(
    db: Session,
    *,
    q: str | None,
    category: str | None,
    level: str | None,
    language: str | None,
    sort: str,
    page: int,
    page_size: int,
) -> tuple[list[Course], int]:
    conditions = []

    query = q.strip() if q else None
    if query:
        pattern = f"%{escape_like(query)}%"
        conditions.append(
            or_(
                Course.title.ilike(pattern, escape="\\"),
                Course.description.ilike(pattern, escape="\\"),
                Course.instructor.ilike(pattern, escape="\\"),
            )
        )

    if category:
        category_id = db.scalar(select(Category.id).where(Category.slug == category))
        if category_id is None:
            raise api_error(404, "category_not_found", "Catégorie introuvable.")
        conditions.append(Course.category_id == category_id)

    if level:
        conditions.append(Course.level == level)
    if language:
        conditions.append(Course.language == language)

    total = db.scalar(select(func.count()).select_from(Course).where(*conditions)) or 0
    statement = (
        select(Course)
        .options(joinedload(Course.category))
        .where(*conditions)
        .order_by(*_ordering(sort, query))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(db.scalars(statement).all()), total


def list_reviews(
    db: Session, course_id: int, *, page: int, page_size: int
) -> tuple[list[tuple[Rating, User]], int]:
    conditions = [Rating.course_id == course_id, Rating.comment.is_not(None)]
    total = db.scalar(select(func.count()).select_from(Rating).where(*conditions)) or 0
    rows = db.execute(
        select(Rating, User)
        .join(User, User.id == Rating.user_id)
        .where(*conditions)
        .order_by(Rating.created_at.desc(), Rating.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return [(rating, author) for rating, author in rows], total
