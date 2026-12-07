"""pieces jointes generiques

Revision ID: 1b91074914d7
Revises: 9d3b6a1c7e2f
Create Date: 2026-09-19 19:41:09.848678

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '1b91074914d7'
down_revision: str | None = '9d3b6a1c7e2f'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    type_entite_piece_jointe = sa.Enum(
        'OBSERVATION_CLIENT', 'OBSERVATION_LIEU', 'TACHE', name='typeentitepiecejointe'
    )
    op.create_table(
        'pieces_jointes',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('entreprise_id', sa.UUID(), nullable=False),
        sa.Column('type_entite', type_entite_piece_jointe, nullable=False),
        sa.Column('entite_id', sa.UUID(), nullable=False),
        sa.Column('nom_fichier', sa.String(length=255), nullable=False),
        sa.Column('type_mime', sa.String(length=50), nullable=False),
        sa.Column('taille_octets', sa.Integer(), nullable=False),
        sa.Column('contenu', sa.LargeBinary(), nullable=False),
        sa.Column('cree_par_id', sa.UUID(), nullable=False),
        sa.Column(
            'cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False
        ),
        sa.ForeignKeyConstraint(['entreprise_id'], ['entreprises.id']),
        sa.ForeignKeyConstraint(['cree_par_id'], ['utilisateurs.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_pieces_jointes_entreprise_id'), 'pieces_jointes', ['entreprise_id'],
    )
    op.create_index(
        op.f('ix_pieces_jointes_entite_id'), 'pieces_jointes', ['entite_id'],
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_pieces_jointes_entite_id'), table_name='pieces_jointes')
    op.drop_index(op.f('ix_pieces_jointes_entreprise_id'), table_name='pieces_jointes')
    op.drop_table('pieces_jointes')
    sa.Enum(name='typeentitepiecejointe').drop(op.get_bind(), checkfirst=True)
