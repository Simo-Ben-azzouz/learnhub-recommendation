from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import LoginThrottle

PASSWORD = "Passw0rd!"


def register(client: TestClient, email: str | None = None) -> dict:
    email = email or f"test-{uuid.uuid4().hex[:12]}@learnhub.dev"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "full_name": "Camille Test"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_register_creates_session_and_profile(client: TestClient) -> None:
    auth = register(client)
    assert auth["token_type"] == "bearer"
    assert auth["user"]["role"] == "learner"
    assert auth["user"]["onboarded_at"] is None

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == auth["user"]["email"]


def test_register_rejects_duplicate_email(client: TestClient) -> None:
    email = f"dup-{uuid.uuid4().hex[:10]}@learnhub.dev"
    register(client, email)
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email.upper(), "password": PASSWORD, "full_name": "Doublon"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "email_taken"


@pytest.mark.parametrize("password", ["short1!", "alllettersonly", "12345678"])
def test_register_rejects_weak_password(client: TestClient, password: str) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"weak-{uuid.uuid4().hex[:10]}@learnhub.dev",
            "password": password,
            "full_name": "Mot de passe faible",
        },
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_login_logout_cycle(client: TestClient) -> None:
    auth = register(client)
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/auth/me").status_code == 401

    login = client.post(
        "/api/v1/auth/login",
        json={"email": auth["user"]["email"], "password": PASSWORD},
    )
    assert login.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200


def test_login_rejects_bad_password(client: TestClient) -> None:
    auth = register(client)
    client.post("/api/v1/auth/logout")
    response = client.post(
        "/api/v1/auth/login",
        json={"email": auth["user"]["email"], "password": "Wrong123!"},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_bearer_token_authentication(client: TestClient) -> None:
    auth = register(client)
    client.cookies.clear()
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {auth['token']}"})
    assert response.status_code == 200
    assert response.json()["id"] == auth["user"]["id"]

    invalid = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-token"})
    assert invalid.status_code == 401


def test_onboarding_interests(client: TestClient) -> None:
    register(client)
    response = client.put("/api/v1/auth/interests", json={"category_ids": [1, 2]})
    assert response.status_code == 200
    body = response.json()
    assert len(body["interests"]) == 2
    assert body["onboarded_at"] is not None

    replaced = client.put("/api/v1/auth/interests", json={"category_ids": [3]})
    assert [item["id"] for item in replaced.json()["interests"]] == [3]


def test_onboarding_rejects_unknown_category(client: TestClient) -> None:
    register(client)
    response = client.put("/api/v1/auth/interests", json={"category_ids": [9999]})
    assert response.status_code == 404
    assert response.json()["code"] == "category_not_found"


def test_mutating_request_from_unknown_origin_is_blocked(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@learnhub.dev", "password": "Admin123!"},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == "origin_not_allowed"


def test_admin_overview_requires_admin_role(client: TestClient) -> None:
    assert client.get("/api/v1/admin/overview").status_code == 401

    register(client)
    forbidden = client.get("/api/v1/admin/overview")
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "forbidden"

    client.post("/api/v1/auth/logout")
    admin = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@learnhub.dev", "password": "Admin123!"},
    )
    assert admin.status_code == 200
    overview = client.get("/api/v1/admin/overview")
    assert overview.status_code == 200
    body = overview.json()
    assert body["courses"] == 300
    assert body["users"] >= 2_000
    assert body["cold_users"] >= 100


def test_login_is_throttled_after_repeated_failures(client: TestClient) -> None:
    email = f"throttle-{uuid.uuid4().hex[:12]}@learnhub.dev"
    for _ in range(5):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "WrongPass1!"},
        )
        assert response.status_code == 401
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPass1!"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "too_many_attempts"


def test_login_throttle_bounds_memory() -> None:
    throttle = LoginThrottle(max_attempts=5, window_seconds=900, max_keys=3)
    for index in range(10):
        throttle.record_failure(f"key-{index}")
    assert len(throttle._failures) <= 3


def test_security_headers_and_auth_cache_control(client: TestClient) -> None:
    health = client.get("/health")
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["referrer-policy"] == "no-referrer"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@learnhub.dev", "password": "Admin123!"},
    )
    assert login.status_code == 200
    assert login.headers["cache-control"] == "no-store"
