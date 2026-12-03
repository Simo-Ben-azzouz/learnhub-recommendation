from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

os.environ.setdefault(
    "DATABASE_URL",
    os.environ.get(
        "TEST_DATABASE_URL", "postgresql+psycopg://learnhub@127.0.0.1:55432/learnhub_test"
    ),
)
os.environ.setdefault("SEED_ANCHOR", "2026-11-01")

from alembic.config import Config

from alembic import command
from app.auth.models import User
from app.catalog.models import Course, Lesson
from app.core.config import get_settings
from app.db.session import SessionLocal, engine
from app.learning.models import Interaction
from app.main import app
from app.recommendations.store import get_model_store
from app.recommendations.training import create_training_run, execute_training
from app.seed.runner import run

BACKEND_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def seeded_database() -> Iterator[None]:
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))

    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    command.upgrade(config, "head")

    run(force=True, anchor=date(2026, 11, 1), seed_value=42)

    with SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(User)) == 2_000
        assert session.scalar(select(func.count()).select_from(Course)) == 300
        assert session.scalar(select(func.count()).select_from(Interaction)) == 30_000
        assert (session.scalar(select(func.count()).select_from(Lesson)) or 0) >= 1_800

    yield


@pytest.fixture(scope="session")
def trained_models(seeded_database: None, tmp_path_factory: pytest.TempPathFactory) -> str:
    """Entraîne les six modèles sur le seed de test et retourne la version active."""
    artifacts_dir = tmp_path_factory.mktemp("artifacts")
    os.environ["ARTIFACTS_DIR"] = str(artifacts_dir)
    get_settings.cache_clear()
    get_model_store.cache_clear()

    with SessionLocal() as session:
        run = create_training_run(session)
        run_id = run.id
        session.commit()

    assert execute_training(run_id) is True
    version = get_model_store().latest_version(SessionLocal())
    assert version == f"r{run_id}"
    get_model_store.cache_clear()
    return version


@pytest.fixture()
def client(seeded_database: None) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def rec_client(trained_models: str) -> Iterator[TestClient]:
    """Client HTTP avec un moteur de recommandation entraîné."""
    get_settings.cache_clear()
    get_model_store.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
