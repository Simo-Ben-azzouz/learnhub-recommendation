from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import distinct, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.auth.models import User
from app.catalog.models import Course, Lesson
from app.catalog.service import course_summary
from app.core.errors import api_error
from app.learning.models import (
    Enrollment,
    Interaction,
    LessonCompletion,
    Rating,
)
from app.learning.schemas import EnrollmentOut
from app.recommendations.cache import invalidate_user


def record_interaction(
    session: Session,
    *,
    user_id: int,
    course_id: int,
    event_type: str,
    moment: datetime | None = None,
) -> None:
    session.add(
        Interaction(
            user_id=user_id,
            course_id=course_id,
            type=event_type,
            created_at=moment or datetime.now(UTC),
        )
    )


def course_progress(session: Session, user_id: int, course_id: int) -> tuple[set[int], int]:
    """Retourne les leçons terminées et le nombre total de leçons du cours."""
    total = (
        session.scalar(
            select(func.count()).select_from(Lesson).where(Lesson.course_id == course_id)
        )
        or 0
    )
    completed = set(
        session.scalars(
            select(LessonCompletion.lesson_id)
            .join(Lesson, Lesson.id == LessonCompletion.lesson_id)
            .where(
                LessonCompletion.user_id == user_id,
                Lesson.course_id == course_id,
            )
        ).all()
    )
    return completed, total


def enrollment_out(session: Session, enrollment: Enrollment, course: Course) -> EnrollmentOut:
    completed, total = course_progress(session, enrollment.user_id, course.id)
    return EnrollmentOut(
        course=course_summary(course),
        enrolled_at=enrollment.enrolled_at,
        completed_at=enrollment.completed_at,
        completed_lessons=len(completed),
        total_lessons=total,
        progress_percent=round(100 * len(completed) / total, 1) if total else 0.0,
        last_lesson_id=enrollment.last_lesson_id,
    )


def enroll(session: Session, user_id: int, course: Course) -> tuple[Enrollment, bool]:
    """Inscrit l'utilisateur. Idempotent : retourne (inscription, créée)."""
    existing = session.scalar(
        select(Enrollment).where(Enrollment.user_id == user_id, Enrollment.course_id == course.id)
    )
    if existing is not None:
        return existing, False

    now = datetime.now(UTC)
    created_id = session.scalar(
        pg_insert(Enrollment)
        .values(user_id=user_id, course_id=course.id, enrolled_at=now)
        .on_conflict_do_nothing(index_elements=["user_id", "course_id"])
        .returning(Enrollment.id)
    )
    if created_id is None:
        existing = session.scalar(
            select(Enrollment).where(
                Enrollment.user_id == user_id, Enrollment.course_id == course.id
            )
        )
        if existing is None:
            raise api_error(409, "enrollment_conflict", "Inscription impossible.")
        return existing, False

    record_interaction(
        session, user_id=user_id, course_id=course.id, event_type="enroll", moment=now
    )
    session.execute(
        update(Course)
        .where(Course.id == course.id)
        .values(enrollment_count=Course.enrollment_count + 1)
    )
    enrollment = session.get(Enrollment, created_id)
    if enrollment is None:
        raise api_error(500, "enrollment_missing", "Inscription introuvable après création.")
    invalidate_user(session, user_id)
    return enrollment, True


def complete_lesson(
    session: Session, user_id: int, lesson: Lesson
) -> tuple[LessonCompletion, bool, bool]:
    """Marque une leçon terminée. Retourne (complétion, créée, cours terminé)."""
    enrollment = session.scalar(
        select(Enrollment).where(
            Enrollment.user_id == user_id, Enrollment.course_id == lesson.course_id
        )
    )
    if enrollment is None:
        raise api_error(
            403,
            "not_enrolled",
            "Inscrivez-vous au cours avant de suivre ses leçons.",
        )

    existing = session.scalar(
        select(LessonCompletion).where(
            LessonCompletion.user_id == user_id,
            LessonCompletion.lesson_id == lesson.id,
        )
    )
    now = datetime.now(UTC)
    created = False
    if existing is None:
        completion = LessonCompletion(user_id=user_id, lesson_id=lesson.id, completed_at=now)
        session.add(completion)
        session.flush()
        record_interaction(
            session,
            user_id=user_id,
            course_id=lesson.course_id,
            event_type="complete_lesson",
            moment=now,
        )
        created = True
    else:
        completion = existing

    enrollment.last_lesson_id = lesson.id
    completed, total = course_progress(session, user_id, lesson.course_id)
    if total and len(completed) >= total and enrollment.completed_at is None:
        enrollment.completed_at = now
    if created:
        invalidate_user(session, user_id)

    return completion, created, enrollment.completed_at is not None


def rate_course(
    session: Session, user_id: int, course: Course, *, score: int, comment: str | None
) -> tuple[Rating, bool]:
    """Crée ou met à jour la note d'un cours. Retourne (note, créée)."""
    enrolled = session.scalar(
        select(Enrollment.id).where(
            Enrollment.user_id == user_id, Enrollment.course_id == course.id
        )
    )
    if enrolled is None:
        raise api_error(403, "not_enrolled", "Inscrivez-vous avant de noter ce cours.")

    now = datetime.now(UTC)
    existing = session.scalar(
        select(Rating).where(Rating.user_id == user_id, Rating.course_id == course.id)
    )
    if existing is None:
        rating = Rating(
            user_id=user_id,
            course_id=course.id,
            score=score,
            comment=comment,
            created_at=now,
            updated_at=now,
        )
        session.add(rating)
        record_interaction(
            session,
            user_id=user_id,
            course_id=course.id,
            event_type="rate",
            moment=now,
        )
        created = True
    else:
        existing.score = score
        existing.comment = comment
        existing.updated_at = now
        rating = existing
        created = False

    session.flush()
    stats = session.execute(
        select(func.avg(Rating.score), func.count()).where(Rating.course_id == course.id)
    ).one()
    course.rating_avg = round(float(stats[0] or 0.0), 2)
    course.rating_count = int(stats[1])
    invalidate_user(session, user_id)
    return rating, created


def record_view(session: Session, user_id: int, course: Course) -> bool:
    """Enregistre une vue, au plus une fois par 24 h et par utilisateur/cours."""
    cutoff = datetime.now(UTC) - timedelta(hours=24)
    existing = session.scalar(
        select(Interaction.id)
        .where(
            Interaction.user_id == user_id,
            Interaction.course_id == course.id,
            Interaction.type == "view",
            Interaction.created_at >= cutoff,
        )
        .limit(1)
    )
    if existing is not None:
        return False
    record_interaction(session, user_id=user_id, course_id=course.id, event_type="view")
    invalidate_user(session, user_id)
    return True


def list_enrollments(
    session: Session, user: User, *, page: int, page_size: int
) -> tuple[list[EnrollmentOut], int]:
    total = (
        session.scalar(
            select(func.count()).select_from(Enrollment).where(Enrollment.user_id == user.id)
        )
        or 0
    )
    rows = session.execute(
        select(
            Enrollment,
            Course,
            func.count(distinct(Lesson.id)),
            func.count(LessonCompletion.id),
        )
        .join(Course, Course.id == Enrollment.course_id)
        .outerjoin(Lesson, Lesson.course_id == Course.id)
        .outerjoin(
            LessonCompletion,
            (LessonCompletion.lesson_id == Lesson.id) & (LessonCompletion.user_id == user.id),
        )
        .where(Enrollment.user_id == user.id)
        .group_by(Enrollment.id, Course.id)
        .order_by(Enrollment.enrolled_at.desc(), Enrollment.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items: list[EnrollmentOut] = []
    for enrollment, course, total_lessons, completed_lessons in rows:
        items.append(
            EnrollmentOut(
                course=course_summary(course),
                enrolled_at=enrollment.enrolled_at,
                completed_at=enrollment.completed_at,
                completed_lessons=int(completed_lessons),
                total_lessons=int(total_lessons),
                progress_percent=(
                    round(100 * int(completed_lessons) / int(total_lessons), 1)
                    if total_lessons
                    else 0.0
                ),
                last_lesson_id=enrollment.last_lesson_id,
            )
        )
    return items, total
