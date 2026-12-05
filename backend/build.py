"""Prépare la base distante au build Vercel : migrations puis données de démo.

Le seed est idempotent : il ne fait rien si des utilisateurs existent déjà. Sur
les déploiements de prévisualisation, la base de production n'est pas modifiée.
"""

from __future__ import annotations

import os
import subprocess
import sys

from sqlalchemy import func, select

from app.db.session import session_scope
from app.learning.models import TrainingRun


def main() -> None:
    if not os.environ.get("DATABASE_URL"):
        print("DATABASE_URL absent : préparation de la base ignorée.")
        return
    if os.environ.get("VERCEL_ENV", "production") != "production":
        print("Environnement non-production : préparation de la base ignorée.")
        return
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    subprocess.run([sys.executable, "-m", "app.seed"], check=True)

    with session_scope() as session:
        has_run = session.scalar(select(func.count()).select_from(TrainingRun)) > 0
    if not has_run:
        # Base neuve : crée le run et l'artefact attendus par l'API.
        subprocess.run([sys.executable, "-m", "app.recommendations.train"], check=True)


if __name__ == "__main__":
    main()
