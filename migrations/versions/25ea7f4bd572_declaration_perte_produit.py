"""declaration perte produit

Revision ID: 25ea7f4bd572
Revises: ccdae1025196
Create Date: 2026-09-20 11:09:14.414747

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '25ea7f4bd572'
down_revision: str | None = 'ccdae1025196'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    statut_validation_terrain = sa.Enum(
        'DECLAREE', 'VALIDEE', 'REJETEE', name='statutvalidationterrain'
    )
    op.create_table(
        'declarations_perte',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('entreprise_id', sa.UUID(), nullable=False),
        sa.Column('tache_id', sa.UUID(), nullable=False),
        sa.Column('lignes', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('statut', statut_validation_terrain, nullable=False),
        sa.Column('declare_par_id', sa.UUID(), nullable=False),
        sa.Column(
            'declare_le',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('valide_par_id', sa.UUID(), nullable=True),
        sa.Column('valide_le', sa.DateTime(timezone=True), nullable=True),
        sa.Column('commentaire_rejet', sa.String(length=1000), nullable=True),
        sa.Column('cout_total_eur', sa.Numeric(10, 2), nullable=True),
        sa.CheckConstraint(
            'cout_total_eur IS NULL OR cout_total_eur >= 0',
            name='ck_declaration_perte_cout_total_non_negatif',
        ),
        sa.ForeignKeyConstraint(['entreprise_id'], ['entreprises.id']),
        sa.ForeignKeyConstraint(['tache_id'], ['taches.id']),
        sa.ForeignKeyConstraint(['declare_par_id'], ['utilisateurs.id']),
        sa.ForeignKeyConstraint(['valide_par_id'], ['utilisateurs.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_declarations_perte_entreprise_id'),
        'declarations_perte',
        ['entreprise_id'],
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_declarations_perte_entreprise_id'), table_name='declarations_perte')
    op.drop_table('declarations_perte')
    sa.Enum(name='statutvalidationterrain').drop(op.get_bind(), checkfirst=True)
