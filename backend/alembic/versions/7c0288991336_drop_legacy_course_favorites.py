"""drop legacy course_favorites table

Revision ID: 7c0288991336
Revises: d79298d50e0b
Create Date: 2026-12-05 00:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "7c0288991336"
down_revision: str | None = "d79298d50e0b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Table héritée d'un ancien schéma (favoris retirés du produit). Les volumes
    # PostgreSQL créés avant la réécriture de la révision initiale la conservent.
    # `IF EXISTS` rend la migration sûre sur un volume ancien comme sur une base
    # créée directement par la révision initiale courante.
    op.execute("DROP INDEX IF EXISTS ix_course_favorites_user_created")
    op.execute("DROP INDEX IF EXISTS ix_course_favorites_course_id")
    op.execute("DROP TABLE IF EXISTS course_favorites")


def downgrade() -> None:
    # La table n'appartient plus au schéma applicatif : aucun retour arrière utile.
    pass
