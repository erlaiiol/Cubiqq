"""aptitude disponibilite ressources

Revision ID: 544b497b998e
Revises: 05512df2d0fd
Create Date: 2026-09-19 18:08:41.773935

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '544b497b998e'
down_revision: str | None = '05512df2d0fd'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    statut_camion = sa.Enum('EN_SERVICE', 'EN_MAINTENANCE', 'HORS_SERVICE', name='statutcamion')
    statut_camion.create(op.get_bind())
    op.add_column(
        'camions',
        sa.Column(
            'statut', statut_camion, nullable=False, server_default='EN_SERVICE',
        ),
    )

    op.add_column('employes', sa.Column('telephone', sa.String(length=30), nullable=True))

    op.create_table(
        'habilitations_employe',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('entreprise_id', sa.UUID(), nullable=False),
        sa.Column('employe_id', sa.UUID(), nullable=False),
        sa.Column('libelle', sa.String(length=120), nullable=False),
        sa.Column('expire_le', sa.Date(), nullable=True),
        sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['entreprise_id'], ['entreprises.id']),
        sa.ForeignKeyConstraint(['employe_id'], ['employes.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_habilitations_employe_entreprise_id'), 'habilitations_employe', ['entreprise_id'],
    )

    op.create_table(
        'indisponibilites_employe',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('entreprise_id', sa.UUID(), nullable=False),
        sa.Column('employe_id', sa.UUID(), nullable=False),
        sa.Column('debut_le', sa.Date(), nullable=False),
        sa.Column('fin_le', sa.Date(), nullable=False),
        sa.Column('motif', sa.String(length=255), nullable=True),
        sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('fin_le >= debut_le', name='ck_indisponibilite_periode_coherente'),
        sa.ForeignKeyConstraint(['entreprise_id'], ['entreprises.id']),
        sa.ForeignKeyConstraint(['employe_id'], ['employes.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_indisponibilites_employe_entreprise_id'), 'indisponibilites_employe', ['entreprise_id'],
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_indisponibilites_employe_entreprise_id'), table_name='indisponibilites_employe')
    op.drop_table('indisponibilites_employe')
    op.drop_index(op.f('ix_habilitations_employe_entreprise_id'), table_name='habilitations_employe')
    op.drop_table('habilitations_employe')
    op.drop_column('employes', 'telephone')
    op.drop_column('camions', 'statut')
    sa.Enum(name='statutcamion').drop(op.get_bind(), checkfirst=True)
