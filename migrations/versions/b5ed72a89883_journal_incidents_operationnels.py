"""journal incidents operationnels

Revision ID: b5ed72a89883
Revises: 1b91074914d7
Create Date: 2026-09-19 20:03:59.327286

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'b5ed72a89883'
down_revision: str | None = '1b91074914d7'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    categorie_incident_operationnel = sa.Enum(
        'RETARD', 'DOMMAGE', 'ACCIDENT', 'AUTRE', name='categorieincidentoperationnel'
    )
    op.create_table(
        'incidents_operationnels',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('entreprise_id', sa.UUID(), nullable=False),
        sa.Column('categorie', categorie_incident_operationnel, nullable=False),
        sa.Column('constate_le', sa.DateTime(timezone=True), nullable=False),
        sa.Column('texte', sa.String(length=1000), nullable=False),
        sa.Column('cout_estime_eur', sa.Numeric(10, 2), nullable=True),
        sa.Column('mission_id', sa.UUID(), nullable=True),
        sa.Column('trajet_id', sa.UUID(), nullable=True),
        sa.Column('tache_id', sa.UUID(), nullable=True),
        sa.Column('camion_id', sa.UUID(), nullable=True),
        sa.Column('bloc_id', sa.UUID(), nullable=True),
        sa.Column('supprime_le', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cree_par_id', sa.UUID(), nullable=False),
        sa.Column(
            'cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False
        ),
        sa.Column(
            'modifie_le',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint(
            'cout_estime_eur IS NULL OR cout_estime_eur >= 0',
            name='ck_incident_cout_estime_non_negatif',
        ),
        sa.CheckConstraint(
            "(mission_id IS NOT NULL)::int + (trajet_id IS NOT NULL)::int"
            " + (tache_id IS NOT NULL)::int + (camion_id IS NOT NULL)::int"
            " + (bloc_id IS NOT NULL)::int = 1",
            name='ck_incident_rattachement_unique',
        ),
        sa.ForeignKeyConstraint(['entreprise_id'], ['entreprises.id']),
        sa.ForeignKeyConstraint(['mission_id'], ['missions.id']),
        sa.ForeignKeyConstraint(['trajet_id'], ['trajets.id']),
        sa.ForeignKeyConstraint(['tache_id'], ['taches.id']),
        sa.ForeignKeyConstraint(['camion_id'], ['camions.id']),
        sa.ForeignKeyConstraint(['bloc_id'], ['blocs.id']),
        sa.ForeignKeyConstraint(['cree_par_id'], ['utilisateurs.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_incidents_operationnels_entreprise_id'),
        'incidents_operationnels',
        ['entreprise_id'],
    )


def downgrade() -> None:
    op.drop_index(
        op.f('ix_incidents_operationnels_entreprise_id'), table_name='incidents_operationnels'
    )
    op.drop_table('incidents_operationnels')
    sa.Enum(name='categorieincidentoperationnel').drop(op.get_bind(), checkfirst=True)
