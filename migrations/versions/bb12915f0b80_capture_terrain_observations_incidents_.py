"""capture terrain observations incidents validation

Revision ID: bb12915f0b80
Revises: 25ea7f4bd572
Create Date: 2026-09-20 11:54:22.158938

Généralise le workflow `DECLAREE`/`VALIDEE`/`REJETEE` de la
[phase 40](../../docs/phase/phase-40-declaration-perte-produit.md) à
`ObservationClientORM`/`ObservationLieuORM`/`IncidentOperationnelORM` (voir
[phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md)) — réutilise l'ENUM
Postgres `statutvalidationterrain` déjà créé par `25ea7f4bd572`, jamais recréé ici (contrairement
au piège documenté dans `e58763c7d9cb_historique_valeur_client.py` pour un *nouveau* type ENUM,
celui-ci existe déjà). Lignes existantes backfillées à `VALIDEE` via `server_default` (déjà
toutes créées par un manager avant cette phase) plutôt qu'un `UPDATE` séparé.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'bb12915f0b80'
down_revision: str | None = '25ea7f4bd572'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    # Type déjà créé par `25ea7f4bd572` (phase 40) — jamais recréé ici, voir docstring du
    # module.
    statut_validation_terrain = sa.Enum(
        'DECLAREE', 'VALIDEE', 'REJETEE', name='statutvalidationterrain'
    )

    op.add_column('observations_client', sa.Column('tache_id', sa.UUID(), nullable=True))
    op.add_column(
        'observations_client',
        sa.Column(
            'statut', statut_validation_terrain, server_default='VALIDEE', nullable=False
        ),
    )
    op.add_column(
        'observations_client', sa.Column('valide_par_id', sa.UUID(), nullable=True)
    )
    op.add_column(
        'observations_client',
        sa.Column('valide_le', sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        'observations_client',
        sa.Column('commentaire_rejet', sa.String(length=1000), nullable=True),
    )
    op.create_foreign_key(
        'fk_observations_client_tache_id_taches',
        'observations_client', 'taches', ['tache_id'], ['id'],
    )
    op.create_foreign_key(
        'fk_observations_client_valide_par_id_utilisateurs',
        'observations_client', 'utilisateurs', ['valide_par_id'], ['id'],
    )

    op.add_column('observations_lieu', sa.Column('tache_id', sa.UUID(), nullable=True))
    op.add_column(
        'observations_lieu',
        sa.Column(
            'statut', statut_validation_terrain, server_default='VALIDEE', nullable=False
        ),
    )
    op.add_column('observations_lieu', sa.Column('valide_par_id', sa.UUID(), nullable=True))
    op.add_column(
        'observations_lieu', sa.Column('valide_le', sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        'observations_lieu',
        sa.Column('commentaire_rejet', sa.String(length=1000), nullable=True),
    )
    op.create_foreign_key(
        'fk_observations_lieu_tache_id_taches',
        'observations_lieu', 'taches', ['tache_id'], ['id'],
    )
    op.create_foreign_key(
        'fk_observations_lieu_valide_par_id_utilisateurs',
        'observations_lieu', 'utilisateurs', ['valide_par_id'], ['id'],
    )

    op.add_column(
        'incidents_operationnels',
        sa.Column(
            'statut', statut_validation_terrain, server_default='VALIDEE', nullable=False
        ),
    )
    op.add_column(
        'incidents_operationnels', sa.Column('valide_par_id', sa.UUID(), nullable=True)
    )
    op.add_column(
        'incidents_operationnels',
        sa.Column('valide_le', sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        'incidents_operationnels',
        sa.Column('commentaire_rejet', sa.String(length=1000), nullable=True),
    )
    op.create_foreign_key(
        'fk_incidents_operationnels_valide_par_id_utilisateurs',
        'incidents_operationnels', 'utilisateurs', ['valide_par_id'], ['id'],
    )


def downgrade() -> None:
    op.drop_constraint(
        'fk_incidents_operationnels_valide_par_id_utilisateurs',
        'incidents_operationnels', type_='foreignkey',
    )
    op.drop_column('incidents_operationnels', 'commentaire_rejet')
    op.drop_column('incidents_operationnels', 'valide_le')
    op.drop_column('incidents_operationnels', 'valide_par_id')
    op.drop_column('incidents_operationnels', 'statut')

    op.drop_constraint(
        'fk_observations_lieu_valide_par_id_utilisateurs',
        'observations_lieu', type_='foreignkey',
    )
    op.drop_constraint(
        'fk_observations_lieu_tache_id_taches', 'observations_lieu', type_='foreignkey'
    )
    op.drop_column('observations_lieu', 'commentaire_rejet')
    op.drop_column('observations_lieu', 'valide_le')
    op.drop_column('observations_lieu', 'valide_par_id')
    op.drop_column('observations_lieu', 'statut')
    op.drop_column('observations_lieu', 'tache_id')

    op.drop_constraint(
        'fk_observations_client_valide_par_id_utilisateurs',
        'observations_client', type_='foreignkey',
    )
    op.drop_constraint(
        'fk_observations_client_tache_id_taches', 'observations_client', type_='foreignkey'
    )
    op.drop_column('observations_client', 'commentaire_rejet')
    op.drop_column('observations_client', 'valide_le')
    op.drop_column('observations_client', 'valide_par_id')
    op.drop_column('observations_client', 'statut')
    op.drop_column('observations_client', 'tache_id')
