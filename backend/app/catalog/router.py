from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import DbDep, OptionalUser
from app.auth.models import User
from app.catalog.models import Course
from app.catalog.schemas import (
    CategoryOut,
    CourseDetail,
    CourseSummary,
    EnrollmentState,
    LessonOut,
    ReviewOut,
)
from app.catalog.service import (
    course_summary,
    get_course,
    list_categories,
    list_reviews,
    search_courses,
)
from app.core.pagination import Page, PageDep
from app.learning.models import Enrollment
from app.learning.service import course_progress

router = APIRouter(tags=["catalogue"])

Level = Literal["debutant", "intermediaire", "avance"]
Language = Literal["fr", "en"]
Sort = Literal["relevance", "popularity", "rating", "newest", "duration"]


@router.get("/categories", response_model=list[CategoryOut], summary="Catégories")
def categories(db: DbDep) -> list[CategoryOut]:
    return list_categories(db)


@router.get("/courses", response_model=Page[CourseSummary], summary="Rechercher des cours")
def courses(
    db: DbDep,
    params: PageDep,
    q: Annotated[str | None, Query(max_length=120, description="Recherche libre")] = None,
    category: Annotated[str | None, Query(max_length=60)] = None,
    level: Annotated[Level | None, Query()] = None,
    language: Annotated[Language | None, Query()] = None,
    sort: Annotated[Sort | None, Query()] = None,
) -> Page[CourseSummary]:
    effective_sort = sort or ("relevance" if q and q.strip() else "popularity")
    items, total = search_courses(
        db,
        q=q,
        category=category,
        level=level,
        language=language,
        sort=effective_sort,
        page=params.page,
        page_size=params.page_size,
    )
    return Page(
        items=[course_summary(course) for course in items],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )


def _enrollment_state(
    db: Session,
    user: User | None,
    course: Course,
    completed: set[int],
    total: int,
) -> EnrollmentState | None:
    if user is None:
        return None
    enrollment = db.scalar(
        select(Enrollment).where(Enrollment.user_id == user.id, Enrollment.course_id == course.id)
    )
    if enrollment is None:
        return EnrollmentState(
            enrolled=False,
            enrolled_at=None,
            completed_at=None,
            completed_lessons=0,
            total_lessons=total,
            progress_percent=0.0,
            last_lesson_id=None,
        )
    return EnrollmentState(
        enrolled=True,
        enrolled_at=enrollment.enrolled_at,
        completed_at=enrollment.completed_at,
        completed_lessons=len(completed),
        total_lessons=total,
        progress_percent=round(100 * len(completed) / total, 1) if total else 0.0,
        last_lesson_id=enrollment.last_lesson_id,
    )


@router.get("/courses/{slug}", response_model=CourseDetail, summary="Détail d'un cours")
def course_detail(slug: str, db: DbDep, user: OptionalUser) -> CourseDetail:
    course = get_course(db, slug)
    if user is None:
        completed: set[int] = set()
        total = len(course.lessons)
    else:
        completed, total = course_progress(db, user.id, course.id)

    summary = course_summary(course)
    return CourseDetail(
        **summary.model_dump(),
        description=course.description,
        lessons=[
            LessonOut(
                id=lesson.id,
                position=lesson.position,
                title=lesson.title,
                summary=lesson.summary,
                duration_minutes=lesson.duration_minutes,
                completed=lesson.id in completed,
            )
            for lesson in course.lessons
        ],
        enrollment=_enrollment_state(db, user, course, completed, total),
    )


@router.get(
    "/courses/{slug}/ratings",
    response_model=Page[ReviewOut],
    summary="Avis d'un cours",
)
def reviews(slug: str, db: DbDep, params: PageDep) -> Page[ReviewOut]:
    course = get_course(db, slug)
    rows, total = list_reviews(db, course.id, page=params.page, page_size=params.page_size)
    return Page(
        items=[
            ReviewOut(
                id=rating.id,
                user_name=author.full_name,
                score=rating.score,
                comment=rating.comment or "",
                created_at=rating.created_at,
            )
            for rating, author in rows
        ],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )
