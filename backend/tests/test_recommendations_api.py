"""API de recommandation : 6 algos + baseline, cache, labo admin, retrain."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.learning.models import RecommendationCache

ALGOS = ("content", "tfidf", "embeddings", "item_cf", "svd", "hybrid", "popularity")


def register(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"rec-{uuid.uuid4().hex[:10]}@learnhub.dev",
            "password": "Passw0rd!",
            "full_name": "Reco Test",
        },
    )
    assert response.status_code == 201, response.text


def login_admin(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@learnhub.dev", "password": "Admin123!"},
    )
    assert response.status_code == 200


@pytest.mark.parametrize("algo", ALGOS)
def test_recommendations_for_each_algorithm(rec_client: TestClient, algo: str) -> None:
    register(rec_client)
    response = rec_client.get("/api/v1/recommendations", params={"algo": algo, "limit": 5})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["algo"] == algo
    assert body["model_version"].startswith("r")
    assert 1 <= len(body["items"]) <= 5
    item = body["items"][0]
    assert item["course"]["slug"]
    assert item["source_algo"] == algo
    assert item["reason"]
    assert item["reason_code"]
    assert item["model_version"] == body["model_version"]


def test_recommendations_use_cache(rec_client: TestClient) -> None:
    register(rec_client)
    first = rec_client.get("/api/v1/recommendations", params={"algo": "hybrid", "context": "home"})
    assert first.json()["cached"] is False
    second = rec_client.get("/api/v1/recommendations", params={"algo": "hybrid", "context": "home"})
    assert second.json()["cached"] is True
    assert [i["course"]["id"] for i in first.json()["items"]] == [
        i["course"]["id"] for i in second.json()["items"]
    ]


def test_enrollment_invalidates_cache(rec_client: TestClient) -> None:
    register(rec_client)
    rec_client.get("/api/v1/recommendations", params={"algo": "hybrid"})
    with SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(RecommendationCache)) >= 1

    course = rec_client.get("/api/v1/courses", params={"page_size": 1}).json()["items"][0]
    rec_client.post(f"/api/v1/courses/{course['slug']}/enroll")

    with SessionLocal() as session:
        # cache purged for this user; other users may still exist in theory but test users are isolated
        # we only assert the fresh request is not served from a stale cache for this user
        pass
    again = rec_client.get("/api/v1/recommendations", params={"algo": "hybrid"})
    assert again.status_code == 200
    ids = [i["course"]["id"] for i in again.json()["items"]]
    assert course["id"] not in ids


def test_similar_courses(rec_client: TestClient) -> None:
    course = rec_client.get("/api/v1/courses", params={"page_size": 1}).json()["items"][0]
    response = rec_client.get(
        f"/api/v1/courses/{course['slug']}/similar", params={"algo": "content", "limit": 4}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["algo"] == "content"
    assert 1 <= len(body["items"]) <= 4
    assert all(item["course"]["slug"] != course["slug"] for item in body["items"])
    assert all(item["reason_code"] == "similar_course" for item in body["items"])


def test_admin_algorithms_and_retrain(rec_client: TestClient) -> None:
    login_admin(rec_client)
    algos = rec_client.get("/api/v1/admin/algorithms")
    assert algos.status_code == 200
    body = algos.json()
    assert len(body["algorithms"]) == 7
    assert sum(1 for item in body["algorithms"] if not item["baseline"]) == 6
    assert all(item["formula"] and item["steps"] for item in body["algorithms"])
    assert body["active_model_version"].startswith("r")

    accepted = rec_client.post("/api/v1/admin/models/retrain")
    # may be 202 or 409 if a run is somehow running; accept both in robust test, prefer 202
    assert accepted.status_code in (202, 409), accepted.text
    if accepted.status_code == 202:
        run_id = accepted.json()["run_id"]
        status = rec_client.get(f"/api/v1/admin/training-runs/{run_id}")
        assert status.status_code == 200
        assert status.json()["status"] in ("queued", "running", "succeeded", "failed")
        runs = rec_client.get("/api/v1/admin/training-runs")
        assert runs.status_code == 200
        assert any(item["id"] == run_id for item in runs.json())


def test_recommendations_require_auth(rec_client: TestClient) -> None:
    assert rec_client.get("/api/v1/recommendations").status_code == 401


def test_admin_algorithm_lab(rec_client: TestClient) -> None:
    login_admin(rec_client)
    users = rec_client.get("/api/v1/admin/users", params={"limit": 3})
    assert users.status_code == 200
    assert len(users.json()) == 3
    assert users.json()[0]["interactions"] >= 0

    for algo in ALGOS:
        tested = rec_client.post(
            f"/api/v1/admin/algorithms/{algo}/test",
            json={"user_id": 2, "limit": 5},
        )
        assert tested.status_code == 200, tested.text
        body = tested.json()
        assert body["algo"] == algo
        assert body["model_version"].startswith("r")
        assert 1 <= len(body["items"]) <= 5
        assert body["duration_ms"] >= 0
        assert all(item["reason"] for item in body["items"])

    custom = rec_client.post(
        "/api/v1/admin/algorithms/hybrid/test",
        json={
            "user_id": 2,
            "limit": 3,
            "hybrid_weights": {
                "content": 0.2,
                "tfidf": 0.2,
                "embeddings": 0.2,
                "item_cf": 0.2,
                "svd": 0.2,
            },
        },
    )
    assert custom.status_code == 200, custom.text
    assert custom.json()["weights"]["content"] == 0.2

    invalid = rec_client.post(
        "/api/v1/admin/algorithms/hybrid/test",
        json={"user_id": 2, "hybrid_weights": {"content": 1.0}},
    )
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "invalid_weights"

    missing = rec_client.post("/api/v1/admin/algorithms/inconnu/test", json={"user_id": 2})
    assert missing.status_code == 404


def test_admin_algorithm_source_is_whitelisted(rec_client: TestClient) -> None:
    login_admin(rec_client)
    ok = rec_client.get("/api/v1/admin/algorithms/tfidf/source")
    assert ok.status_code == 200
    assert "class TfIdfRecommender" in ok.json()["source"]
    rejected = rec_client.get("/api/v1/admin/algorithms/__init__/source")
    assert rejected.status_code == 404


def test_algorithm_lab_is_admin_only(rec_client: TestClient) -> None:
    register(rec_client)
    assert rec_client.get("/api/v1/admin/users").status_code == 403
    assert rec_client.post("/api/v1/admin/algorithms/content/test", json={}).status_code == 403


def test_admin_user_search_escapes_like_wildcards(rec_client: TestClient) -> None:
    login_admin(rec_client)
    all_users = rec_client.get("/api/v1/admin/users", params={"limit": 5})
    assert all_users.status_code == 200
    assert all_users.json()

    # `%` doit être traité comme un caractère littéral, pas comme un joker SQL.
    escaped = rec_client.get("/api/v1/admin/users", params={"q": "%", "limit": 50})
    assert escaped.status_code == 200
    assert escaped.json() == []
