from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient


def register_learner(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"learn-{uuid.uuid4().hex[:10]}@learnhub.dev",
            "password": "Passw0rd!",
            "full_name": "Apprenant Test",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def first_course(client: TestClient) -> dict:
    items = client.get("/api/v1/courses", params={"page_size": 1}).json()["items"]
    assert items
    return items[0]


def test_enrollment_is_idempotent_and_listed(client: TestClient) -> None:
    register_learner(client)
    course = first_course(client)
    slug = course["slug"]

    created = client.post(f"/api/v1/courses/{slug}/enroll")
    assert created.status_code == 201
    assert created.json()["course"]["slug"] == slug
    assert created.json()["progress_percent"] == 0.0

    repeated = client.post(f"/api/v1/courses/{slug}/enroll")
    assert repeated.status_code == 200
    assert repeated.json()["enrolled_at"] == created.json()["enrolled_at"]

    mine = client.get("/api/v1/me/enrollments")
    assert mine.status_code == 200
    assert any(item["course"]["slug"] == slug for item in mine.json()["items"])


def test_lesson_progress_and_course_completion(client: TestClient) -> None:
    register_learner(client)
    course = first_course(client)
    detail = client.get(f"/api/v1/courses/{course['slug']}").json()
    lessons = detail["lessons"]
    client.post(f"/api/v1/courses/{course['slug']}/enroll")

    last: dict = {}
    for index, lesson in enumerate(lessons):
        response = client.post(f"/api/v1/lessons/{lesson['id']}/complete")
        assert response.status_code == 200
        last = response.json()
        assert last["already_completed"] is False
        assert last["completed_lessons"] == index + 1
        assert last["progress_percent"] == pytest.approx(round(100 * (index + 1) / len(lessons), 1))

        if index == 0:
            repeated = client.post(f"/api/v1/lessons/{lesson['id']}/complete")
            assert repeated.json()["already_completed"] is True
            assert repeated.json()["completed_lessons"] == 1

    assert last["course_completed"] is True
    assert last["progress_percent"] == 100.0

    mine = client.get("/api/v1/me/enrollments").json()["items"]
    enrollment = next(item for item in mine if item["course"]["slug"] == course["slug"])
    assert enrollment["completed_at"] is not None
    assert enrollment["progress_percent"] == 100.0
    assert enrollment["last_lesson_id"] == lessons[-1]["id"]


def test_lesson_completion_requires_enrollment(client: TestClient) -> None:
    register_learner(client)
    course = first_course(client)
    lesson_id = client.get(f"/api/v1/courses/{course['slug']}").json()["lessons"][0]["id"]

    response = client.post(f"/api/v1/lessons/{lesson_id}/complete")
    assert response.status_code == 403
    assert response.json()["code"] == "not_enrolled"


def test_rating_requires_enrollment_and_updates_aggregates(client: TestClient) -> None:
    register_learner(client)
    course = first_course(client)
    slug = course["slug"]

    refused = client.post(f"/api/v1/courses/{slug}/rating", json={"score": 5})
    assert refused.status_code == 403
    assert refused.json()["code"] == "not_enrolled"

    client.post(f"/api/v1/courses/{slug}/enroll")
    created = client.post(
        f"/api/v1/courses/{slug}/rating",
        json={"score": 4, "comment": "  Très bon cours  "},
    )
    assert created.status_code == 200
    body = created.json()
    assert body["created"] is True
    assert body["comment"] == "Très bon cours"
    assert body["course_rating_count"] == course["rating_count"] + 1
    assert 1 <= body["course_rating_avg"] <= 5

    updated = client.post(f"/api/v1/courses/{slug}/rating", json={"score": 2}).json()
    assert updated["created"] is False
    assert updated["comment"] is None
    assert updated["course_rating_count"] == course["rating_count"] + 1


def test_view_is_deduplicated(client: TestClient) -> None:
    register_learner(client)
    slug = first_course(client)["slug"]

    first = client.post(f"/api/v1/courses/{slug}/view")
    assert first.status_code == 200
    assert first.json()["recorded"] is True

    second = client.post(f"/api/v1/courses/{slug}/view")
    assert second.json()["recorded"] is False


def test_learning_endpoints_require_authentication(client: TestClient) -> None:
    slug = first_course(client)["slug"]
    assert client.post(f"/api/v1/courses/{slug}/enroll").status_code == 401
    assert client.get("/api/v1/me/enrollments").status_code == 401
    assert client.post(f"/api/v1/courses/{slug}/view").status_code == 401
