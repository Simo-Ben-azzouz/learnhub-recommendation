from __future__ import annotations

import logging

from fastapi import APIRouter, Response

from app.auth.dependencies import CurrentUser, DbDep
from app.catalog.models import Lesson
from app.catalog.service import get_course
from app.core.errors import api_error
from app.core.pagination import Page, PageDep
from app.learning.schemas import (
    EnrollmentOut,
    LessonCompleteOut,
    RatingOut,
    RatingRequest,
    ViewOut,
)
from app.learning.service import (
    complete_lesson,
    course_progress,
    enroll,
    enrollment_out,
    list_enrollments,
    rate_course,
    record_view,
)

logger = logging.getLogger("learnhub.learning")
router = APIRouter(tags=["apprentissage"])


@router.post(
    "/courses/{slug}/enroll",
    response_model=EnrollmentOut,
    status_code=201,
    summary="S'inscrire à un cours (idempotent)",
)
def enroll_course(slug: str, response: Response, user: CurrentUser, db: DbDep) -> EnrollmentOut:
    course = get_course(db, slug)
    enrollment, created = enroll(db, user.id, course)
    if not created:
        response.status_code = 200
    else:
        logger.info("learning.enroll", extra={"user_id": user.id, "course_id": course.id})
    return enrollment_out(db, enrollment, course)


@router.post(
    "/courses/{slug}/view",
    response_model=ViewOut,
    summary="Enregistrer une consultation (dédupliquée sur 24 h)",
)
def view_course(slug: str, user: CurrentUser, db: DbDep) -> ViewOut:
    course = get_course(db, slug)
    recorded = record_view(db, user.id, course)
    return ViewOut(recorded=recorded)


@router.post(
    "/courses/{slug}/rating",
    response_model=RatingOut,
    summary="Noter un cours (création ou mise à jour)",
)
def rate(slug: str, payload: RatingRequest, user: CurrentUser, db: DbDep) -> RatingOut:
    course = get_course(db, slug)
    rating, created = rate_course(db, user.id, course, score=payload.score, comment=payload.comment)
    logger.info(
        "learning.rating",
        extra={"user_id": user.id, "course_id": course.id, "score": payload.score},
    )
    return RatingOut(
        id=rating.id,
        score=rating.score,
        comment=rating.comment,
        created_at=rating.created_at,
        updated_at=rating.updated_at,
        created=created,
        course_rating_avg=course.rating_avg,
        course_rating_count=course.rating_count,
    )


@router.post(
    "/lessons/{lesson_id}/complete",
    response_model=LessonCompleteOut,
    summary="Marquer une leçon comme terminée (idempotent)",
)
def complete(lesson_id: int, user: CurrentUser, db: DbDep) -> LessonCompleteOut:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise api_error(404, "lesson_not_found", "Leçon introuvable.")

    completion, created, course_completed = complete_lesson(db, user.id, lesson)
    completed, total = course_progress(db, user.id, lesson.course_id)
    if created:
        logger.info(
            "learning.lesson.completed",
            extra={
                "user_id": user.id,
                "course_id": lesson.course_id,
                "lesson_id": lesson.id,
            },
        )
    return LessonCompleteOut(
        lesson_id=lesson.id,
        completed_at=completion.completed_at,
        already_completed=not created,
        completed_lessons=len(completed),
        total_lessons=total,
        progress_percent=round(100 * len(completed) / total, 1) if total else 0.0,
        course_completed=course_completed,
    )


@router.get(
    "/me/enrollments",
    response_model=Page[EnrollmentOut],
    summary="Mes inscriptions avec progression",
)
def my_enrollments(user: CurrentUser, db: DbDep, params: PageDep) -> Page[EnrollmentOut]:
    items, total = list_enrollments(db, user, page=params.page, page_size=params.page_size)
    return Page(items=items, page=params.page, page_size=params.page_size, total=total)
