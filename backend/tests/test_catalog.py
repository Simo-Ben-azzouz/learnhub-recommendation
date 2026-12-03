from __future__ import annotations

import uuid

from fastapi.testclient import TestClient


def first_course(client: TestClient) -> dict:
    response = client.get("/api/v1/courses", params={"page_size": 1})
    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    return items[0]


def test_categories(client: TestClient) -> None:
    response = client.get("/api/v1/categories")
    assert response.status_code == 200
    categories = response.json()
    assert len(categories) == 12
    assert sum(category["course_count"] for category in categories) == 300
    assert all(category["color"].startswith("#") for category in categories)


def test_search_matches_titles(client: TestClient) -> None:
    response = client.get("/api/v1/courses", params={"q": "react"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] > 0
    assert any("react" in item["title"].lower() for item in body["items"])


def test_search_escapes_wildcards(client: TestClient) -> None:
    response = client.get("/api/v1/courses", params={"q": "%"})
    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_filter_by_category_and_level(client: TestClient) -> None:
    by_category = client.get(
        "/api/v1/courses", params={"category": "developpement-web", "page_size": 48}
    )
    assert by_category.status_code == 200
    assert all(
        item["category"]["slug"] == "developpement-web" for item in by_category.json()["items"]
    )

    by_level = client.get(
        "/api/v1/courses",
        params={"category": "developpement-web", "level": "debutant", "page_size": 48},
    )
    assert by_level.status_code == 200
    assert all(item["level"] == "debutant" for item in by_level.json()["items"])


def test_filter_by_language(client: TestClient) -> None:
    response = client.get("/api/v1/courses", params={"language": "en", "page_size": 48})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] > 0
    assert all(item["language"] == "en" for item in body["items"])


def test_sort_by_duration_and_newest(client: TestClient) -> None:
    durations = client.get("/api/v1/courses", params={"sort": "duration", "page_size": 48}).json()[
        "items"
    ]
    values = [item["duration_minutes"] for item in durations]
    assert values == sorted(values)

    newest = client.get("/api/v1/courses", params={"sort": "newest", "page_size": 48}).json()[
        "items"
    ]
    dates = [item["published_at"] for item in newest]
    assert dates == sorted(dates, reverse=True)


def test_pagination_is_stable_and_bounded(client: TestClient) -> None:
    first = client.get("/api/v1/courses", params={"page": 1, "page_size": 5}).json()
    second = client.get("/api/v1/courses", params={"page": 2, "page_size": 5}).json()

    assert first["page"] == 1
    assert first["page_size"] == 5
    assert first["total"] == second["total"]
    assert len(first["items"]) == 5
    assert len(second["items"]) == 5
    assert {item["id"] for item in first["items"]}.isdisjoint(
        {item["id"] for item in second["items"]}
    )

    invalid = client.get("/api/v1/courses", params={"page_size": 0})
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "validation_error"


def test_course_detail_contains_lessons(client: TestClient) -> None:
    course = first_course(client)
    response = client.get(f"/api/v1/courses/{course['slug']}")
    assert response.status_code == 200
    body = response.json()
    assert body["slug"] == course["slug"]
    assert body["cover_url"] == f"/api/v1/covers/{course['slug']}.svg"
    assert len(body["lessons"]) >= 6
    assert body["enrollment"] is None
    assert [lesson["position"] for lesson in body["lessons"]] == list(
        range(1, len(body["lessons"]) + 1)
    )
    assert all(lesson["completed"] is False for lesson in body["lessons"])


def test_course_detail_for_authenticated_learner(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": f"detail-{uuid.uuid4().hex[:10]}@learnhub.dev",
            "password": "Passw0rd!",
            "full_name": "Lecteur Test",
        },
    )
    course = first_course(client)
    body = client.get(f"/api/v1/courses/{course['slug']}").json()
    assert body["enrollment"]["enrolled"] is False
    assert body["enrollment"]["progress_percent"] == 0.0


def test_unknown_course_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/courses/cours-inexistant")
    assert response.status_code == 404
    assert response.json()["code"] == "course_not_found"


def test_course_reviews(client: TestClient) -> None:
    with_reviews = client.get("/api/v1/courses", params={"sort": "rating", "page_size": 48}).json()[
        "items"
    ]
    course = next(item for item in with_reviews if item["rating_count"] > 0)

    response = client.get(f"/api/v1/courses/{course['slug']}/ratings")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] > 0
    review = body["items"][0]
    assert 1 <= review["score"] <= 5
    assert review["comment"]
    assert review["user_name"]
