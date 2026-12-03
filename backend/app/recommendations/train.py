"""CLI d'entraînement : ``python -m app.recommendations.train [--force]``."""

from __future__ import annotations

import argparse
import logging

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import session_scope
from app.learning.models import TrainingRun
from app.recommendations.store import get_model_store
from app.recommendations.training import create_training_run, execute_training

logger = logging.getLogger("learnhub.recsys")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Entraîne les algorithmes et publie un nouvel artefact versionné."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Réentraîne même si un modèle réussi existe déjà.",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)

    with session_scope() as session:
        store = get_model_store()
        current = store.latest_version(session)
        artifact_ready = current is not None and store.path_for(current).exists()
        if artifact_ready and not args.force:
            print(f"Modèle déjà entraîné : {current}. Utilisez --force pour réentraîner.")
            return 0
        if current is not None and not artifact_ready:
            print(f"Artefact {current} absent (disque éphémère ?), réentraînement.")
        new_run = create_training_run(session)
        run_id = new_run.id
        print(f"Entraînement démarré (run {run_id}).")

    success = execute_training(run_id)

    with session_scope() as session:
        finished = session.get(TrainingRun, run_id)
        status = finished.status if finished is not None else "failed"
        metrics = dict(finished.metrics or {}) if finished is not None else {}

    if not success:
        print(f"Échec de l'entraînement (run {run_id}). Consultez les logs.")
        return 1
    print(f"Entraînement terminé : {status}, version r{run_id}.")
    if metrics:
        print(
            "Métriques : "
            f"{metrics.get('n_users_with_history', 0)} apprenants actifs, "
            f"{metrics.get('n_items', 0)} cours, "
            f"RMSE entraînement {float(metrics.get('rating_rmse', 0.0)):.3f}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
