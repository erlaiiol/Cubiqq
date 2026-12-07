"""historique valeur client

Revision ID: e58763c7d9cb
Revises: 0f9bbf223581
Create Date: 2026-09-19 08:56:09.745901

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'e58763c7d9cb'
down_revision: str | None = '0f9bbf223581'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    # `op.add_column` (ALTER TABLE) ne crée pas automatiquement le type ENUM référencé,
    # contrairement à `op.create_table` — il faut le créer explicitement d'abord (même piège
    # que `38c9b98298fb_cycle_de_vie_des_blocs.py`).
    statut_relation = sa.Enum('BONNE', 'NEUTRE', 'DIFFICILE', 'A_RISQUE', name='statutrelationclient')
    statut_relation.create(op.get_bind(), checkfirst=True)
    op.add_column('clients', sa.Column('statut_relation', statut_relation, nullable=True))
    op.add_column('observations_client', sa.Column('employe_id', sa.UUID(), nullable=True))
    op.create_foreign_key(
        'fk_observations_client_employe_id_employes',
        'observations_client', 'employes', ['employe_id'], ['id'],
    )
    op.add_column('taches', sa.Column('execute_par_id', sa.UUID(), nullable=True))
    op.create_foreign_key(
        'fk_taches_execute_par_id_employes', 'taches', 'employes', ['execute_par_id'], ['id'],
    )
    op.add_column('taches', sa.Column('debute_le', sa.DateTime(timezone=True), nullable=True))
    op.add_column('taches', sa.Column('termine_le', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('taches', 'termine_le')
    op.drop_column('taches', 'debute_le')
    op.drop_constraint('fk_taches_execute_par_id_employes', 'taches', type_='foreignkey')
    op.drop_column('taches', 'execute_par_id')
    op.drop_constraint(
        'fk_observations_client_employe_id_employes', 'observations_client', type_='foreignkey'
    )
    op.drop_column('observations_client', 'employe_id')
    op.drop_column('clients', 'statut_relation')
    sa.Enum(name='statutrelationclient').drop(op.get_bind(), checkfirst=True)
