from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date

import pytest

from app.seed.generator import (
    COLD_COURSE_COUNT,
    COLD_USER_COUNT,
    TOTAL_COURSES,
    TOTAL_INTERACTIONS,
    TOTAL_USERS,
    SeedData,
    generate,
)

ANCHOR = date(2026, 11, 1)


@pytest.fixture(scope="module")
def data() -> SeedData:
    return generate(seed=42, anchor=ANCHOR)


def test_volumes(data: SeedData) -> None:
    assert len(data.categories) == 12
    assert len(data.courses) == TOTAL_COURSES
    assert len(data.users) == TOTAL_USERS
    assert len(data.interactions) == TOTAL_INTERACTIONS
    assert len(data.lessons) >= TOTAL_COURSES * 6


def test_demo_accounts(data: SeedData) -> None:
    by_email = {user.email: user for user in data.users}
    assert by_email["admin@learnhub.dev"].role == "admin"
    assert by_email["simo@learnhub.dev"].role == "learner"
    assert by_email["cold@learnhub.dev"].role == "learner"
    assert by_email["admin@learnhub.dev"].password == "Admin123!"
    assert by_email["simo@learnhub.dev"].password == "Learner123!"
    assert by_email["cold@learnhub.dev"].password == "Learner123!"


def test_cold_start_cohorts(data: SeedData) -> None:
    assert len(data.cold_course_ids) == COLD_COURSE_COUNT
    assert len(data.cold_user_ids) == COLD_USER_COUNT

    cold_users = set(data.cold_user_ids)
    cold_courses = set(data.cold_course_ids)

    assert not any(row.user_id in cold_users for row in data.interactions)
    assert not any(row.course_id in cold_courses for row in data.interactions)
    assert not any(row.user_id in cold_users for row in data.enrollments)
    assert not any(row.user_id in cold_users for row in data.ratings)


def test_every_active_user_has_enough_history(data: SeedData) -> None:
    cold_users = set(data.cold_user_ids)
    counts = Counter(row.user_id for row in data.interactions)
    active = [
        user.id for user in data.users if user.role == "learner" and user.id not in cold_users
    ]
    assert len(active) == TOTAL_USERS - COLD_USER_COUNT - 1
    assert all(counts[user_id] >= 8 for user_id in active)


def test_every_warm_course_has_interactions(data: SeedData) -> None:
    touched = {row.course_id for row in data.interactions}
    warm = {course.id for course in data.courses} - set(data.cold_course_ids)
    assert touched == warm


def test_interactions_are_chronological_per_user(data: SeedData) -> None:
    grouped: dict[int, list] = defaultdict(list)
    for row in data.interactions:
        grouped[row.user_id].append(row.created_at)
    for moments in grouped.values():
        assert moments == sorted(moments)


def test_interactions_after_account_creation_and_publication(data: SeedData) -> None:
    accounts = {user.id: user.created_at for user in data.users}
    publications = {course.id: course.published_at for course in data.courses}
    for row in data.interactions:
        assert row.created_at > accounts[row.user_id]
        assert row.created_at > publications[row.course_id]


def test_no_orphan_learning_rows(data: SeedData) -> None:
    enrollments = {(row.user_id, row.course_id) for row in data.enrollments}
    assert len(enrollments) == len(data.enrollments)

    lesson_to_course = {lesson.id: lesson.course_id for lesson in data.lessons}
    completed: set[tuple[int, int]] = set()
    for row in data.completions:
        key = (row.user_id, lesson_to_course[row.lesson_id])
        assert key in enrollments, "une leçon terminée doit appartenir à une inscription"
        completed.add((row.user_id, row.lesson_id))
    assert len(completed) == len(data.completions)

    ratings = {(row.user_id, row.course_id) for row in data.ratings}
    assert len(ratings) == len(data.ratings)
    assert all(1 <= row.score <= 5 for row in data.ratings)
    assert all(comment is None or len(comment) > 5 for comment in (r.comment for r in data.ratings))


def test_enrollment_completion_is_consistent(data: SeedData) -> None:
    lessons_per_course = Counter(lesson.course_id for lesson in data.lessons)
    lesson_to_course = {lesson.id: lesson.course_id for lesson in data.lessons}
    completed_by_course = Counter(
        (row.user_id, lesson_to_course[row.lesson_id]) for row in data.completions
    )
    for enrollment in data.enrollments:
        key = (enrollment.user_id, enrollment.course_id)
        if completed_by_course[key] >= lessons_per_course[enrollment.course_id]:
            assert enrollment.completed_at is not None
        else:
            assert enrollment.completed_at is None


def test_long_tail_distribution(data: SeedData) -> None:
    counts = Counter(row.course_id for row in data.interactions)
    top_count = TOTAL_COURSES // 10
    share = sum(sorted(counts.values(), reverse=True)[:top_count]) / TOTAL_INTERACTIONS
    assert 0.30 <= share <= 0.75, f"part du top 10 % hors cible : {share:.3f}"

    median = sorted(counts.values())[len(counts) // 2]
    assert median < max(counts.values()) / 4, "la distribution doit être fortement asymétrique"


def test_course_structure(data: SeedData) -> None:
    lessons_per_course = Counter(lesson.course_id for lesson in data.lessons)
    for course in data.courses:
        count = lessons_per_course[course.id]
        assert 6 <= count <= 12
        total = sum(
            lesson.duration_minutes for lesson in data.lessons if lesson.course_id == course.id
        )
        assert total == course.duration_minutes
        assert course.description
        assert "lorem" not in course.description.lower()

    slugs = [course.slug for course in data.courses]
    assert len(set(slugs)) == TOTAL_COURSES


def test_interactions_stay_in_window(data: SeedData) -> None:
    anchor = date(2026, 11, 1)
    for row in data.interactions:
        assert row.created_at.date() <= anchor
        assert (anchor - row.created_at.date()).days <= 420


def test_seed_is_deterministic(data: SeedData) -> None:
    other = generate(seed=42, anchor=ANCHOR)
    assert other.fingerprint() == data.fingerprint()
    assert [row.created_at for row in other.interactions] == [
        row.created_at for row in data.interactions
    ]


def test_seed_changes_with_another_seed(data: SeedData) -> None:
    other = generate(seed=43, anchor=ANCHOR)
    assert other.fingerprint() != data.fingerprint()
