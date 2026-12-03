from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.catalog.models import Category, Course
from app.db.session import SessionLocal
from app.learning.models import Interaction
from app.seed.runner import run


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert response.headers["x-request-id"]


def test_seeded_catalogue(client: TestClient) -> None:
    with SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(Course)) == 300
        assert session.scalar(select(func.count()).select_from(Category)) == 12


def test_seed_is_idempotent(client: TestClient) -> None:
    with SessionLocal() as session:
        before = session.scalar(select(func.count()).select_from(Interaction))

    created = run(force=False, anchor=date(2026, 11, 1), seed_value=42)
    assert created is False

    with SessionLocal() as session:
        after = session.scalar(select(func.count()).select_from(Interaction))
    assert after == before


def test_cover_endpoint(client: TestClient) -> None:
    with SessionLocal() as session:
        slug = session.scalar(select(Course.slug).order_by(Course.id))
    assert slug is not None

    response = client.get(f"/api/v1/covers/{slug}.svg")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")
    assert response.headers["cache-control"].startswith("public")
    etag = response.headers["etag"]
    assert response.text.startswith("<svg")

    cached = client.get(f"/api/v1/covers/{slug}.svg", headers={"If-None-Match": etag})
    assert cached.status_code == 304

    missing = client.get("/api/v1/covers/inconnu.svg")
    assert missing.status_code == 404
    assert missing.json()["code"] == "course_not_found"
