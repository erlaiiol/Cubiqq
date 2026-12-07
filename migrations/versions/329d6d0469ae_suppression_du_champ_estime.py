"""suppression du champ estime

Revision ID: 329d6d0469ae
Revises: 5c1735105eb3
Create Date: 2026-08-25 00:26:56.101912

La distinction "bloc estimé" (posée en phase 7) reposait sur un malentendu produit/technique
— il n'existe pas de sous-catégorie "estimée" de bloc, un bloc est un bloc, point. La
suppression/restauration standard (corbeille, déjà en place) couvre déjà le cas "un bloc peut
être créé puis supprimé en fin de mission (ou pas)". Voir la correction dans
docs/phase/phase-7-cycle-vie-blocs.md.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '329d6d0469ae'
down_revision: str | None = '5c1735105eb3'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    op.drop_column('blocs', 'estime')


def downgrade() -> None:
    op.add_column(
        'blocs',
        sa.Column(
            'estime',
            sa.Boolean(),
            server_default=sa.text('false'),
            nullable=False,
        ),
    )
