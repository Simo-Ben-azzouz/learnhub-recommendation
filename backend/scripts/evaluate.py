"""Exécute l'évaluation hors ligne réelle et écrit CSV, JSON, Markdown.

Usage :
    cd backend
    python scripts/evaluate.py [--output-dir evaluation_results]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Permet l'exécution directe depuis backend/ ou backend/scripts/
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.db.session import session_scope  # noqa: E402
from app.recommendations.evaluation import run_evaluation, write_reports  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Évaluation hors ligne des algorithmes de recommandation."
    )
    parser.add_argument(
        "--output-dir",
        default="evaluation_results",
        help="Dossier de sortie (CSV, JSON, Markdown).",
    )
    parser.add_argument(
        "--copy-to",
        default=None,
        help="Copie optionnelle du rapport Markdown (ex. ../EVALUATION.md).",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)

    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = BACKEND_ROOT / output_dir

    with session_scope() as session:
        report = run_evaluation(session)
    paths = write_reports(report, output_dir)

    if args.copy_to:
        target = Path(args.copy_to)
        if not target.is_absolute():
            target = (BACKEND_ROOT / target).resolve()
        target.write_text(paths["markdown"].read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Markdown copié : {target}")

    print(f"Évaluation terminée : {report.split['eligible_users']} utilisateurs évalués.")
    for result in report.results:
        rmse = "" if result.rmse is None else f" rmse={result.rmse:.4f}"
        print(
            f"- {result.algo:10s} P@10={result.precision_at_10:.4f} "
            f"R@10={result.recall_at_10:.4f} NDCG@10={result.ndcg_at_10:.4f} "
            f"MAP@10={result.map_at_10:.4f} Cov@10={result.coverage_at_10:.4f}{rmse}"
        )
    for kind, path in paths.items():
        print(f"{kind}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
