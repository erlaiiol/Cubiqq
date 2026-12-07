"""prix produits boites

Revision ID: b494aad5af58
Revises: 383e1411b37b
Create Date: 2026-09-06 21:30:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'b494aad5af58'
down_revision: str | None = '383e1411b37b'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    op.add_column(
        'produits',
        sa.Column('prix_unitaire_eur', sa.Numeric(10, 2), server_default='0', nullable=False),
    )
    op.create_check_constraint(
        'ck_produit_prix_non_negatif', 'produits', 'prix_unitaire_eur >= 0'
    )
    op.add_column(
        'boites',
        sa.Column('prix_unitaire_eur', sa.Numeric(10, 2), server_default='0', nullable=False),
    )
    op.create_check_constraint(
        'ck_boite_prix_non_negatif', 'boites', 'prix_unitaire_eur >= 0'
    )


def downgrade() -> None:
    op.drop_constraint('ck_boite_prix_non_negatif', 'boites', type_='check')
    op.drop_column('boites', 'prix_unitaire_eur')
    op.drop_constraint('ck_produit_prix_non_negatif', 'produits', type_='check')
    op.drop_column('produits', 'prix_unitaire_eur')
