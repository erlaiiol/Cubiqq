"""historisation prix composition

Revision ID: 05512df2d0fd
Revises: e58763c7d9cb
Create Date: 2026-09-19 09:30:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op


revision: str = '05512df2d0fd'
down_revision: str | None = 'e58763c7d9cb'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    # Aucun changement de schéma : `blocs.composition` reste une colonne JSONB (voir
    # [phase 30](../docs/phase/phase-30-historisation-prix.md)) — seul un nouveau champ
    # `prix_unitaire_eur_au_moment` apparaît désormais sur chaque ligne, ajouté côté serveur à
    # l'écriture (`api/routers/blocs.py`). Ici, on ne fait que rétro-remplir les compositions
    # déjà enregistrées avec le prix catalogue *actuel* de leur produit — la meilleure
    # approximation disponible rétroactivement (aucune donnée réelle en production à ce jour,
    # voir positioning.md), pas une vraie valeur historique.
    op.execute(
        """
        UPDATE blocs
        SET composition = (
            SELECT jsonb_agg(
                ligne || jsonb_build_object(
                    'prix_unitaire_eur_au_moment',
                    COALESCE(
                        (
                            SELECT p.prix_unitaire_eur
                            FROM produits p
                            WHERE p.id = (ligne->>'produit_id')::uuid
                        ),
                        0
                    )
                )
            )
            FROM jsonb_array_elements(blocs.composition) AS ligne
        )
        WHERE composition <> '[]'::jsonb
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE blocs
        SET composition = (
            SELECT jsonb_agg(ligne - 'prix_unitaire_eur_au_moment')
            FROM jsonb_array_elements(blocs.composition) AS ligne
        )
        WHERE composition <> '[]'::jsonb
        """
    )
