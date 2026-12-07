"""clients lieux observations

Revision ID: 0f9bbf223581
Revises: 52b87eeeca58
Create Date: 2026-09-19 00:00:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0f9bbf223581'
down_revision: str | None = '52b87eeeca58'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    op.create_table(
        'clients',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('entreprise_id', sa.UUID(), nullable=False),
        sa.Column('nom', sa.String(length=120), nullable=False),
        sa.Column('contact_nom', sa.String(length=120), nullable=True),
        sa.Column('contact_telephone', sa.String(length=30), nullable=True),
        sa.Column('delai_paiement_jours', sa.Integer(), nullable=True),
        sa.Column('remise_pourcentage', sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column('tarif_negocie_note', sa.String(length=255), nullable=True),
        sa.Column('supprime_le', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('modifie_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('delai_paiement_jours >= 0', name='ck_client_delai_paiement_non_negatif'),
        sa.CheckConstraint(
            'remise_pourcentage >= 0 AND remise_pourcentage <= 100',
            name='ck_client_remise_pourcentage_bornee',
        ),
        sa.ForeignKeyConstraint(['entreprise_id'], ['entreprises.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_clients_entreprise_id'), 'clients', ['entreprise_id'])

    op.create_table(
        'lieux',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('entreprise_id', sa.UUID(), nullable=False),
        sa.Column('nom', sa.String(length=120), nullable=False),
        sa.Column('adresse', sa.String(length=255), nullable=True),
        sa.Column('latitude', sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column('longitude', sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column('client_id', sa.UUID(), nullable=True),
        sa.Column('hauteur_quai_cm', sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column('horaire_livraison_debut', sa.Time(), nullable=True),
        sa.Column('horaire_livraison_fin', sa.Time(), nullable=True),
        sa.Column('tonnage_max_kg', sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column('gabarit_max_hauteur_cm', sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column('gabarit_max_largeur_cm', sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column('type_restriction_circulation', sa.String(length=120), nullable=True),
        sa.Column('zone_faible_emission', sa.Boolean(), nullable=True),
        sa.Column('supprime_le', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('modifie_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('hauteur_quai_cm IS NULL OR hauteur_quai_cm > 0', name='ck_lieu_hauteur_quai_positive'),
        sa.CheckConstraint('tonnage_max_kg IS NULL OR tonnage_max_kg > 0', name='ck_lieu_tonnage_max_positif'),
        sa.CheckConstraint(
            'gabarit_max_hauteur_cm IS NULL OR gabarit_max_hauteur_cm > 0',
            name='ck_lieu_gabarit_max_hauteur_positif',
        ),
        sa.CheckConstraint(
            'gabarit_max_largeur_cm IS NULL OR gabarit_max_largeur_cm > 0',
            name='ck_lieu_gabarit_max_largeur_positif',
        ),
        sa.ForeignKeyConstraint(['entreprise_id'], ['entreprises.id']),
        sa.ForeignKeyConstraint(['client_id'], ['clients.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_lieux_entreprise_id'), 'lieux', ['entreprise_id'])

    op.create_table(
        'observations_client',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('entreprise_id', sa.UUID(), nullable=False),
        sa.Column('client_id', sa.UUID(), nullable=False),
        sa.Column(
            'categorie',
            sa.Enum('QUALITE', 'DEFAUT', 'COMPORTEMENT', 'AUTRE', name='categorieobservationclient'),
            nullable=False,
        ),
        sa.Column('score', sa.Integer(), nullable=True),
        sa.Column('constate_le', sa.Date(), nullable=False),
        sa.Column('texte', sa.String(length=1000), nullable=False),
        sa.Column('mission_id', sa.UUID(), nullable=True),
        sa.Column('cree_par_id', sa.UUID(), nullable=False),
        sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('score IS NULL OR (score >= 1 AND score <= 5)', name='ck_observation_client_score_borne'),
        sa.ForeignKeyConstraint(['entreprise_id'], ['entreprises.id']),
        sa.ForeignKeyConstraint(['client_id'], ['clients.id']),
        sa.ForeignKeyConstraint(['mission_id'], ['missions.id']),
        sa.ForeignKeyConstraint(['cree_par_id'], ['utilisateurs.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_observations_client_entreprise_id'), 'observations_client', ['entreprise_id'])

    op.create_table(
        'observations_lieu',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('entreprise_id', sa.UUID(), nullable=False),
        sa.Column('lieu_id', sa.UUID(), nullable=False),
        sa.Column(
            'categorie',
            sa.Enum('QUALITE', 'DEFAUT', 'AUTRE', name='categorieobservationlieu'),
            nullable=False,
        ),
        sa.Column('constate_le', sa.Date(), nullable=False),
        sa.Column('texte', sa.String(length=1000), nullable=False),
        sa.Column('mission_id', sa.UUID(), nullable=True),
        sa.Column('cree_par_id', sa.UUID(), nullable=False),
        sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['entreprise_id'], ['entreprises.id']),
        sa.ForeignKeyConstraint(['lieu_id'], ['lieux.id']),
        sa.ForeignKeyConstraint(['mission_id'], ['missions.id']),
        sa.ForeignKeyConstraint(['cree_par_id'], ['utilisateurs.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_observations_lieu_entreprise_id'), 'observations_lieu', ['entreprise_id'])

    op.add_column('blocs', sa.Column('lieu_id', sa.UUID(), nullable=True))
    op.create_foreign_key(
        'fk_blocs_lieu_id_lieux', 'blocs', 'lieux', ['lieu_id'], ['id'], ondelete='SET NULL',
    )
    op.add_column('arrets', sa.Column('lieu_id', sa.UUID(), nullable=True))
    op.create_foreign_key(
        'fk_arrets_lieu_id_lieux', 'arrets', 'lieux', ['lieu_id'], ['id'], ondelete='SET NULL',
    )


def downgrade() -> None:
    op.drop_constraint('fk_arrets_lieu_id_lieux', 'arrets', type_='foreignkey')
    op.drop_column('arrets', 'lieu_id')
    op.drop_constraint('fk_blocs_lieu_id_lieux', 'blocs', type_='foreignkey')
    op.drop_column('blocs', 'lieu_id')
    op.drop_index(op.f('ix_observations_lieu_entreprise_id'), table_name='observations_lieu')
    op.drop_table('observations_lieu')
    op.drop_index(op.f('ix_observations_client_entreprise_id'), table_name='observations_client')
    op.drop_table('observations_client')
    op.drop_index(op.f('ix_lieux_entreprise_id'), table_name='lieux')
    op.drop_table('lieux')
    op.drop_index(op.f('ix_clients_entreprise_id'), table_name='clients')
    op.drop_table('clients')
    sa.Enum(name='categorieobservationlieu').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='categorieobservationclient').drop(op.get_bind(), checkfirst=True)
