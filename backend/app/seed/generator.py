"""Générateur de données synthétiques déterministe.

Aucune I/O : `generate(seed, anchor)` produit les mêmes lignes pour les mêmes entrées.
"""

from __future__ import annotations

import random
import unicodedata
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256

from app.seed.content import (
    AUDIENCES,
    CATEGORIES,
    COMMENTS,
    FIRST_NAMES,
    INSTRUCTORS,
    LAST_NAMES,
    LESSON_SEQUENCE,
    LEVEL_LABELS,
    TOPICS,
)

TOTAL_COURSES = 300
TOTAL_USERS = 2_000
TOTAL_INTERACTIONS = 30_000
COLD_COURSE_COUNT = 20
COLD_USER_COUNT = 100

ADMIN_ID = 1
DEMO_LEARNER_ID = 2
DEMO_COLD_ID = 3

ADMIN_EMAIL = "admin@learnhub.dev"
DEMO_LEARNER_EMAIL = "simo@learnhub.dev"
DEMO_COLD_EMAIL = "cold@learnhub.dev"
ADMIN_PASSWORD = "Admin123!"
LEARNER_PASSWORD = "Learner123!"

PROFILES: tuple[tuple[str, ...], ...] = (
    ("developpement-web", "design-ux-ui"),
    ("data-science", "intelligence-artificielle"),
    ("intelligence-artificielle", "data-science"),
    ("cybersecurite", "cloud-devops"),
    ("cloud-devops", "cybersecurite"),
    ("design-ux-ui", "developpement-web"),
    ("marketing-digital", "design-ux-ui"),
    ("gestion-projet", "finance"),
    ("finance", "gestion-projet"),
    ("langues",),
    ("sante-bien-etre", "langues"),
    ("photographie", "design-ux-ui"),
)


@dataclass(frozen=True, slots=True)
class CategoryRow:
    id: int
    slug: str
    name: str
    color: str


@dataclass(frozen=True, slots=True)
class LessonRow:
    id: int
    course_id: int
    position: int
    title: str
    summary: str
    duration_minutes: int
    video_url: str | None


@dataclass(frozen=True, slots=True)
class CourseRow:
    id: int
    slug: str
    title: str
    description: str
    category_id: int
    level: str
    language: str
    duration_minutes: int
    instructor: str
    published_at: datetime
    latent_quality: float


@dataclass(frozen=True, slots=True)
class UserRow:
    id: int
    email: str
    full_name: str
    role: str
    password: str | None
    onboarded: bool
    created_at: datetime
    interests: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class InteractionRow:
    user_id: int
    course_id: int
    type: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class EnrollmentRow:
    user_id: int
    course_id: int
    enrolled_at: datetime
    last_lesson_id: int | None
    completed_at: datetime | None


@dataclass(frozen=True, slots=True)
class CompletionRow:
    user_id: int
    lesson_id: int
    completed_at: datetime


@dataclass(frozen=True, slots=True)
class RatingRow:
    user_id: int
    course_id: int
    score: int
    comment: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class SeedData:
    categories: tuple[CategoryRow, ...]
    courses: tuple[CourseRow, ...]
    lessons: tuple[LessonRow, ...]
    users: tuple[UserRow, ...]
    interactions: tuple[InteractionRow, ...]
    enrollments: tuple[EnrollmentRow, ...]
    completions: tuple[CompletionRow, ...]
    ratings: tuple[RatingRow, ...]
    cold_course_ids: tuple[int, ...]
    cold_user_ids: tuple[int, ...]

    def fingerprint(self) -> str:
        """Empreinte stable des volumes et de l'ordre des interactions."""
        digest = sha256()
        digest.update(f"{len(self.courses)}:{len(self.users)}:{len(self.interactions)}".encode())
        for interaction in self.interactions:
            digest.update(
                f"{interaction.user_id}:{interaction.course_id}:{interaction.type}:"
                f"{interaction.created_at.isoformat()}|".encode()
            )
        for course in self.courses:
            digest.update(f"{course.id}:{course.slug}:{course.title}|".encode())
        return digest.hexdigest()


def slugify(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value)
    ascii_value = "".join(char for char in folded if not unicodedata.combining(char))
    cleaned = "".join(char.lower() if char.isalnum() else "-" for char in ascii_value)
    return "-".join(part for part in cleaned.split("-") if part)


def _anchor_datetime(anchor: date) -> datetime:
    return datetime.combine(anchor, time.min, tzinfo=UTC)


def _build_categories() -> tuple[CategoryRow, ...]:
    return tuple(
        CategoryRow(id=index, slug=seed.slug, name=seed.name, color=seed.color)
        for index, seed in enumerate(CATEGORIES, start=1)
    )


def _lesson_indexes(count: int, rng: random.Random) -> list[int]:
    if count <= 2:
        return list(range(count))
    middle = sorted(rng.sample(range(1, len(LESSON_SEQUENCE) - 1), count - 2))
    return [0, *middle, len(LESSON_SEQUENCE) - 1]


def _course_description(
    *, title: str, level: str, duration: int, outcomes: tuple[str, ...], rng: random.Random
) -> str:
    template = rng.randrange(4)
    audience = AUDIENCES[level]
    level_label = LEVEL_LABELS[level]
    first, second, third, fourth = outcomes
    if template == 0:
        return (
            f"« {title} » est un cours {level_label} de {duration} minutes conçu pour {audience}. "
            f"Vous y travaillerez pour {first}, {second} et {third}. Le parcours alterne "
            f"démonstrations, ateliers guidés et étude de cas finale, avec une attention "
            f"particulière portée à {fourth}."
        )
    if template == 1:
        return (
            f"{title} vous accompagne de la théorie à la pratique en {duration} minutes. "
            f"Au programme : apprendre à {first}, à {second} et à {third}. Chaque module se "
            f"termine par un exercice court pour ancrer les acquis, et le dernier module propose "
            f"un bilan complet."
        )
    if template == 2:
        return (
            f"Ce cours {level_label} de {duration} minutes combine {first} et {second}. "
            f"Vous terminerez par {third}, avec une grille d'évaluation fournie pour progresser "
            f"seul. Les exemples sont issus de projets réels et adaptés à {audience}."
        )
    return (
        f"{title} propose un parcours {level_label} centré sur la pratique. En {duration} minutes, "
        f"vous apprendrez à {first}, à {second} et à {third}. Les prérequis sont indiqués dans la "
        f"première leçon, et chaque chapitre inclut un récapitulatif téléchargeable."
    )


def _build_courses(
    categories: tuple[CategoryRow, ...], anchor: datetime, rng: random.Random
) -> tuple[tuple[CourseRow, ...], tuple[LessonRow, ...], dict[int, float]]:
    courses: list[CourseRow] = []
    lessons: list[LessonRow] = []
    used_slugs: set[str] = set()
    lesson_id = 1
    course_id = 1

    for category, category_seed in zip(categories, CATEGORIES, strict=True):
        topics = TOPICS[category.slug]
        if len(topics) != 25:
            raise ValueError(f"{category.slug} doit contenir 25 sujets, reçu {len(topics)}")

        for topic in topics:
            level = rng.choices(
                ["debutant", "intermediaire", "avance"], weights=[0.4, 0.4, 0.2], k=1
            )[0]
            language = "en" if rng.random() < 0.08 else "fr"
            title = f"{topic} (English)" if language == "en" else topic

            slug = slugify(title)
            if slug in used_slugs:
                slug = f"{slug}-{category.slug}"
            used_slugs.add(slug)

            duration = rng.choice([120, 180, 240, 300, 360, 480, 600, 720])
            duration += rng.randrange(-15, 16)
            duration = max(90, duration)

            lesson_count = rng.randint(6, 12)
            indexes = _lesson_indexes(lesson_count, rng)
            weights = [rng.uniform(0.7, 1.3) for _ in indexes]
            weight_total = sum(weights)
            raw = [max(5, round(duration * weight / weight_total)) for weight in weights]
            delta = duration - sum(raw)
            raw[-1] = max(5, raw[-1] + delta)
            while sum(raw) != duration:
                raw[-1] += duration - sum(raw)

            published_at = anchor - timedelta(days=rng.randint(200, 730), hours=rng.randint(0, 23))
            description = _course_description(
                title=title,
                level=level,
                duration=duration,
                outcomes=category_seed.outcomes,
                rng=rng,
            )

            courses.append(
                CourseRow(
                    id=course_id,
                    slug=slug,
                    title=title,
                    description=description,
                    category_id=category.id,
                    level=level,
                    language=language,
                    duration_minutes=duration,
                    instructor=rng.choice(INSTRUCTORS),
                    published_at=published_at,
                    latent_quality=round(max(-2.0, min(2.0, rng.gauss(0.0, 0.9))), 4),
                )
            )

            for position, index in enumerate(indexes, start=1):
                lesson_title, lesson_summary = LESSON_SEQUENCE[index]
                if position == 1:
                    lesson_title = f"Bienvenue dans « {title} »"
                lessons.append(
                    LessonRow(
                        id=lesson_id,
                        course_id=course_id,
                        position=position,
                        title=lesson_title,
                        summary=lesson_summary,
                        duration_minutes=raw[position - 1],
                        video_url=None,
                    )
                )
                lesson_id += 1

            course_id += 1

    if len(courses) != TOTAL_COURSES:
        raise ValueError(f"attendu {TOTAL_COURSES} cours, généré {len(courses)}")

    cold_ids = tuple(range(15, TOTAL_COURSES + 1, 15))
    if len(cold_ids) != COLD_COURSE_COUNT:
        raise ValueError(f"attendu {COLD_COURSE_COUNT} cours froids, reçu {len(cold_ids)}")

    cold_set = set(cold_ids)
    popularity = {
        course.id: (1.0 if course.id in cold_set else rng.paretovariate(1.8)) for course in courses
    }
    return tuple(courses), tuple(lessons), popularity


def _build_users(anchor: datetime, rng: random.Random) -> tuple[UserRow, ...]:
    users: list[UserRow] = []

    for user_id in range(1, TOTAL_USERS + 1):
        created_at = anchor - timedelta(
            days=rng.randint(200, 700), hours=rng.randint(0, 23), minutes=rng.randint(0, 59)
        )

        if user_id == ADMIN_ID:
            email = ADMIN_EMAIL
            full_name = "Admin LearnHub"
            role = "admin"
            password = ADMIN_PASSWORD
            interests: tuple[int, ...] = (2, 3)
        elif user_id == DEMO_LEARNER_ID:
            email = DEMO_LEARNER_EMAIL
            full_name = "Simo Apprenant"
            role = "learner"
            password = LEARNER_PASSWORD
            interests = (2, 3, 1)
        elif user_id == DEMO_COLD_ID:
            email = DEMO_COLD_EMAIL
            full_name = "Camille Nouvelle"
            role = "learner"
            password = LEARNER_PASSWORD
            interests = (2, 3)
        else:
            email = f"user{user_id:04d}@learnhub.dev"
            full_name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            role = "learner"
            password = None
            profile = rng.choice(PROFILES)
            interests = tuple(
                sorted(
                    CATEGORIES.index(next(c for c in CATEGORIES if c.slug == slug)) + 1
                    for slug in profile
                )
            )
            if rng.random() < 0.25:
                extra = rng.randint(1, len(CATEGORIES))
                interests = tuple(sorted({*interests, extra}))

        users.append(
            UserRow(
                id=user_id,
                email=email,
                full_name=full_name,
                role=role,
                password=password,
                onboarded=True,
                created_at=created_at,
                interests=interests,
            )
        )

    return tuple(users)


def _weighted_course(
    rng: random.Random,
    courses: list[CourseRow],
    weights: list[float],
    seen: set[int],
) -> CourseRow | None:
    for _ in range(40):
        course = rng.choices(courses, weights=weights, k=1)[0]
        if course.id not in seen:
            return course
    remaining = [course for course in courses if course.id not in seen]
    return rng.choice(remaining) if remaining else None


def _comment(score: int, rng: random.Random) -> str | None:
    if rng.random() > 0.42:
        return None
    if score >= 4:
        bucket = "positive"
    elif score == 3:
        bucket = "mixed"
    else:
        bucket = "critical"
    return rng.choice(COMMENTS[bucket])


def _generate_interactions(
    users: tuple[UserRow, ...],
    courses: tuple[CourseRow, ...],
    lessons_by_course: dict[int, tuple[LessonRow, ...]],
    popularity: dict[int, float],
    cold_course_ids: tuple[int, ...],
    cold_user_ids: tuple[int, ...],
    anchor: datetime,
    rng: random.Random,
) -> tuple[
    tuple[InteractionRow, ...],
    tuple[EnrollmentRow, ...],
    tuple[CompletionRow, ...],
    tuple[RatingRow, ...],
]:
    cold_set = set(cold_course_ids)
    warm_courses = [course for course in courses if course.id not in cold_set]
    base_popularity = {course.id: popularity[course.id] ** 0.85 for course in warm_courses}

    active_users = [
        user for user in users if user.role == "learner" and user.id not in set(cold_user_ids)
    ]
    quotas = {user.id: 8 + rng.randrange(16) for user in active_users}
    quotas[DEMO_LEARNER_ID] = 40

    delta = TOTAL_INTERACTIONS - sum(quotas.values())
    active_ids = [user.id for user in active_users]
    if delta > 0:
        for _ in range(delta):
            quotas[rng.choice(active_ids)] += 1
    elif delta < 0:
        candidates = [user_id for user_id in active_ids if quotas[user_id] > 8]
        for _ in range(-delta):
            user_id = rng.choice(candidates)
            quotas[user_id] -= 1
            if quotas[user_id] <= 8:
                candidates.remove(user_id)

    interactions: list[InteractionRow] = []
    enrollments: list[EnrollmentRow] = []
    completions: list[CompletionRow] = []
    ratings: list[RatingRow] = []

    for user in active_users:
        interest_set = set(user.interests)
        weights = [
            base_popularity[course.id] * (3.0 if course.category_id in interest_set else 0.2)
            for course in warm_courses
        ]
        user_bias = rng.gauss(0.0, 0.3)

        raw: list[tuple[str, CourseRow, LessonRow | None, int | None, str | None]] = []
        seen: set[int] = set()

        while len(raw) < quotas[user.id]:
            course = _weighted_course(rng, warm_courses, weights, seen)
            if course is None:
                break
            seen.add(course.id)
            raw.append(("view", course, None, None, None))

            enrolled = rng.random() < 0.85 or len(seen) == 1
            if not enrolled:
                continue
            raw.append(("enroll", course, None, None, None))

            course_lessons = lessons_by_course[course.id]
            if rng.random() < 0.18:
                completed_count = len(course_lessons)
            else:
                completed_count = rng.randint(1, min(4, len(course_lessons)))
            for lesson in course_lessons[:completed_count]:
                raw.append(("complete_lesson", course, lesson, None, None))

            if rng.random() < 0.55:
                score = round(
                    3.75
                    + 0.55 * course.latent_quality
                    + user_bias
                    + rng.gauss(0.0, 0.75)
                    + (0.25 if completed_count == len(course_lessons) else 0.0)
                )
                score = max(1, min(5, int(score)))
                raw.append(("rate", course, None, score, _comment(score, rng)))

        raw = raw[: quotas[user.id]]

        days_ago = rng.randint(0, 6) if rng.random() < 0.12 else rng.randint(7, 175)
        end = anchor - timedelta(days=days_ago, hours=rng.randint(0, 23))

        times: list[datetime] = [end]
        for _ in range(len(raw) - 1):
            times.append(times[-1] - timedelta(minutes=rng.randint(20, 600)))
        times.reverse()

        user_enrollments: dict[int, list[datetime]] = {}
        user_completions: dict[int, list[tuple[LessonRow, datetime]]] = {}

        for (event_type, course, lesson_row, score_value, comment_text), moment in zip(
            raw, times, strict=True
        ):
            interactions.append(
                InteractionRow(
                    user_id=user.id, course_id=course.id, type=event_type, created_at=moment
                )
            )
            if event_type == "enroll":
                user_enrollments.setdefault(course.id, []).append(moment)
            elif event_type == "complete_lesson" and lesson_row is not None:
                user_completions.setdefault(course.id, []).append((lesson_row, moment))
                completions.append(
                    CompletionRow(user_id=user.id, lesson_id=lesson_row.id, completed_at=moment)
                )
            elif event_type == "rate" and score_value is not None:
                ratings.append(
                    RatingRow(
                        user_id=user.id,
                        course_id=course.id,
                        score=score_value,
                        comment=comment_text,
                        created_at=moment,
                    )
                )

        for course_id, enrolled_moments in user_enrollments.items():
            course_lessons = lessons_by_course[course_id]
            completed = user_completions.get(course_id, [])
            last_lesson = max(completed, key=lambda item: item[1])[0] if completed else None
            completed_at = (
                max(moment for _, moment in completed)
                if len(completed) >= len(course_lessons)
                else None
            )
            enrollments.append(
                EnrollmentRow(
                    user_id=user.id,
                    course_id=course_id,
                    enrolled_at=min(enrolled_moments),
                    last_lesson_id=last_lesson.id if last_lesson else None,
                    completed_at=completed_at,
                )
            )

    if len(interactions) != TOTAL_INTERACTIONS:
        raise ValueError(f"attendu {TOTAL_INTERACTIONS} interactions, généré {len(interactions)}")

    return tuple(interactions), tuple(enrollments), tuple(completions), tuple(ratings)


def generate(*, seed: int = 42, anchor: date | None = None) -> SeedData:
    """Construit l'intégralité du jeu de données en mémoire."""
    reference = anchor or date.today()
    anchor_dt = _anchor_datetime(reference)
    rng = random.Random(seed)

    categories = _build_categories()
    courses, lessons, popularity = _build_courses(categories, anchor_dt, rng)
    users = _build_users(anchor_dt, rng)

    lessons_by_course: dict[int, tuple[LessonRow, ...]] = {}
    for lesson in lessons:
        lessons_by_course.setdefault(lesson.course_id, ())
        lessons_by_course[lesson.course_id] = (*lessons_by_course[lesson.course_id], lesson)

    cold_course_ids = tuple(range(15, TOTAL_COURSES + 1, 15))
    cold_user_ids = tuple([DEMO_COLD_ID, *range(4, 4 + COLD_USER_COUNT - 1)])

    interactions, enrollments, completions, ratings = _generate_interactions(
        users,
        courses,
        lessons_by_course,
        popularity,
        cold_course_ids,
        cold_user_ids,
        anchor_dt,
        rng,
    )

    return SeedData(
        categories=categories,
        courses=courses,
        lessons=lessons,
        users=users,
        interactions=interactions,
        enrollments=enrollments,
        completions=completions,
        ratings=ratings,
        cold_course_ids=cold_course_ids,
        cold_user_ids=cold_user_ids,
    )
