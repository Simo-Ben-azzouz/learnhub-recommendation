"""Tests de pureté : `app.recsys` ne dépend ni de FastAPI, ni de SQLAlchemy, ni de l'app."""

from __future__ import annotations

import ast
from pathlib import Path

FORBIDDEN_PREFIXES = ("fastapi", "sqlalchemy", "starlette", "uvicorn", "alembic")
FORBIDDEN_INTERNAL = (
    "app.auth",
    "app.catalog",
    "app.learning",
    "app.admin",
    "app.db",
    "app.core",
    "app.recommendations",
    "app.seed",
    "app.main",
)


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def test_recsys_has_no_framework_dependencies() -> None:
    recsys_dir = Path(__file__).resolve().parents[1] / "app" / "recsys"
    assert recsys_dir.is_dir()
    for path in sorted(recsys_dir.rglob("*.py")):
        for name in _imports(path):
            assert not any(
                name == prefix or name.startswith(f"{prefix}.") for prefix in FORBIDDEN_PREFIXES
            ), f"{path}: import interdit {name}"
            assert not any(
                name == prefix or name.startswith(f"{prefix}.") for prefix in FORBIDDEN_INTERNAL
            ), f"{path}: dépendance applicative interdite {name}"
