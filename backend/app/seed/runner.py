"""Écriture du seed en base, idempotente et journalisée."""

from __future__ import annotations

import argparse
import logging
from collections import Counter
from datetime import UTC, date, datetime

from sqlalchemy import func, insert, select, text
from sqlalchemy.orm import Session

from app.auth.models import User, UserInterest
from app.catalog.models import Category, Course, Lesson
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import DISABLED_PASSWORD_HASH, hash_password
from app.db.session import session_scope
from app.learning.models import Enrollment, Interaction, LessonCompletion, Rating
from app.seed.generator import SeedData, generate

logger = logging.getLogger("learnhub.seed")

TABLES_IN_TRUNCATE_ORDER = (
    "training_runs",
    "recommendation_cache",
    "ratings",
    "lesson_completions",
    "enrollments",
    "interactions",
    "user_interests",
    "lessons",
    "courses",
    "categories",
    "users",
)

SEQUENCE_TABLES = (
    "categories",
    "users",
    "courses",
    "lessons",
    "interactions",
    "enrollments",
    "lesson_completions",
    "ratings",
)


def _insert(session: Session, data: SeedData) -> None:
    session.execute(
        insert(Category),
        [
            {"id": row.id, "slug": row.slug, "name": row.name, "color": row.color}
            for row in data.categories
        ],
    )

    session.execute(
        insert(User),
        [
            {
                "id": row.id,
                "email": row.email,
                "password_hash": (
                    hash_password(row.password) if row.password else DISABLED_PASSWORD_HASH
                ),
                "full_name": row.full_name,
                "role": row.role,
                "onboarded_at": row.created_at,
                "created_at": row.created_at,
            }
            for row in data.users
        ],
    )

    session.execute(
        insert(Course),
        [
            {
                "id": row.id,
                "slug": row.slug,
                "title": row.title,
                "description": row.description,
                "category_id": row.category_id,
                "level": row.level,
                "language": row.language,
                "duration_minutes": row.duration_minutes,
                "instructor": row.instructor,
                "published_at": row.published_at,
            }
            for row in data.courses
        ],
    )

    session.execute(
        insert(Lesson),
        [
            {
                "id": row.id,
                "course_id": row.course_id,
                "position": row.position,
                "title": row.title,
                "summary": row.summary,
                "duration_minutes": row.duration_minutes,
                "video_url": row.video_url,
            }
            for row in data.lessons
        ],
    )

    session.execute(
        insert(UserInterest),
        [
            {"user_id": user.id, "category_id": category_id}
            for user in data.users
            for category_id in user.interests
        ],
    )

    session.execute(
        insert(Interaction),
        [
            {
                "user_id": row.user_id,
                "course_id": row.course_id,
                "type": row.type,
                "created_at": row.created_at,
            }
            for row in data.interactions
        ],
    )

    session.execute(
        insert(Enrollment),
        [
            {
                "user_id": row.user_id,
                "course_id": row.course_id,
                "enrolled_at": row.enrolled_at,
                "last_lesson_id": row.last_lesson_id,
                "completed_at": row.completed_at,
            }
            for row in data.enrollments
        ],
    )

    session.execute(
        insert(LessonCompletion),
        [
            {
                "user_id": row.user_id,
                "lesson_id": row.lesson_id,
                "completed_at": row.completed_at,
            }
            for row in data.completions
        ],
    )

    session.execute(
        insert(Rating),
        [
            {
                "user_id": row.user_id,
                "course_id": row.course_id,
                "score": row.score,
                "comment": row.comment,
                "created_at": row.created_at,
                "updated_at": row.created_at,
            }
            for row in data.ratings
        ],
    )


def _reset_sequences(session: Session) -> None:
    for table in SEQUENCE_TABLES:
        session.execute(
            text(
                f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                f"COALESCE((SELECT MAX(id) FROM {table}), 1))"
            )
        )


def _refresh_aggregates(session: Session) -> None:
    session.execute(
        text(
            """
            UPDATE courses SET
                rating_avg = COALESCE(
                    (SELECT AVG(score) FROM ratings WHERE ratings.course_id = courses.id), 0
                ),
                rating_count = (
                    SELECT COUNT(*) FROM ratings WHERE ratings.course_id = courses.id
                ),
                enrollment_count = (
                    SELECT COUNT(*) FROM enrollments WHERE enrollments.course_id = courses.id
                )
            """
        )
    )


def _top_share(data: SeedData) -> float:
    counts = Counter(row.course_id for row in data.interactions)
    top_count = max(1, len(data.courses) // 10)
    top_total = sum(sorted(counts.values(), reverse=True)[:top_count])
    return round(top_total / len(data.interactions), 4)


def run(*, force: bool = False, anchor: date, seed_value: int) -> bool:
    """Écrit le seed. Retourne False si la base était déjà peuplée."""
    data = generate(seed=seed_value, anchor=anchor)

    with session_scope() as session:
        existing = session.scalar(select(func.count()).select_from(User)) or 0
        if existing and not force:
            logger.info("seed.skipped", extra={"n_users": existing})
            return False

        if force:
            session.execute(
                text("TRUNCATE TABLE " + ", ".join(TABLES_IN_TRUNCATE_ORDER) + " CASCADE")
            )

        _insert(session, data)
        _reset_sequences(session)
        _refresh_aggregates(session)

        logger.info(
            "seed.completed",
            extra={
                "n_users": len(data.users),
                "n_items": len(data.courses),
                "n_interactions": len(data.interactions),
                "n_users_trained": len(data.users) - len(data.cold_user_ids) - 1,
                "n_cold_users": len(data.cold_user_ids),
                "n_cold_courses": len(data.cold_course_ids),
                "top10_share": _top_share(data),
            },
        )

    return True


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)

    parser = argparse.ArgumentParser(description="Seed déterministe LearnHub")
    parser.add_argument("--force", action="store_true", help="réinitialise toutes les tables")
    parser.add_argument("--anchor", type=date.fromisoformat, help="date d'ancrage (AAAA-MM-JJ)")
    parser.add_argument("--seed", type=int, default=settings.seed)
    args = parser.parse_args()

    anchor = args.anchor or settings.seed_anchor or datetime.now(UTC).date()
    created = run(force=args.force, anchor=anchor, seed_value=args.seed)
    if created:
        print(f"Seed terminé — ancrage {anchor.isoformat()}, graine {args.seed}.")
    else:
        print("Base déjà peuplée — utilisez --force pour réinitialiser.")


if __name__ == "__main__":
    main()
