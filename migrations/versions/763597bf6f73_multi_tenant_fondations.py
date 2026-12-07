"""multi tenant fondations

Revision ID: 763597bf6f73
Revises: a3f7c8e1d9b2
Create Date: 2026-09-17 10:06:31.385880

Voir [phase 24](../../docs/phase/phase-24-multi-tenant-fondations.md) — passage d'un
déploiement mono-entreprise à un modèle multi-tenant. Aucune donnée de production réelle à
migrer à ce jour (voir positioning.md) : toutes les lignes existantes sont rattachées à une
entreprise "Démo" créée par cette migration, pas de logique de migration multi-tenant complexe.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '763597bf6f73'
down_revision: str | None = 'a3f7c8e1d9b2'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None

# Tables métier existantes rattachables à une entreprise (voir phase 24, "Périmètre technique")
# — traitées de façon identique : colonne nullable, backfill vers l'entreprise "Démo", colonne
# rendue NOT NULL, puis FK + index. `journees` est backfillée avec les autres mais traitée à
# part pour sa contrainte UNIQUE (voir plus bas).
_TABLES_ENTREPRISE_SIMPLE = (
    "camions",
    "blocs",
    "produits",
    "boites",
    "journees",
    "employes",
    "missions",
    "trajets",
    "arrets",
    "taches",
    "calculs",
)

_ENTREPRISE_DEMO_ID = uuid.uuid4()


def _ajouter_colonne_entreprise_id_backfillee(table: str) -> None:
    op.add_column(table, sa.Column("entreprise_id", sa.UUID(), nullable=True))
    op.execute(
        sa.text(f"UPDATE {table} SET entreprise_id = :entreprise_id").bindparams(
            entreprise_id=_ENTREPRISE_DEMO_ID
        )
    )
    op.alter_column(table, "entreprise_id", nullable=False)
    op.create_foreign_key(
        f"fk_{table}_entreprise_id_entreprises",
        table,
        "entreprises",
        ["entreprise_id"],
        ["id"],
    )
    op.create_index(op.f(f"ix_{table}_entreprise_id"), table, ["entreprise_id"])


def upgrade() -> None:
    op.create_table(
        "entreprises",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("actif", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("logo", sa.LargeBinary(), nullable=True),
        sa.Column("logo_type_mime", sa.String(length=50), nullable=True),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "modifie_le",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute(
        sa.text(
            "INSERT INTO entreprises (id, nom, actif) VALUES (:id, 'Démo', true)"
        ).bindparams(id=_ENTREPRISE_DEMO_ID)
    )

    # L'ancienne ligne singleton (voir phase 19) n'a pas besoin d'être portée vers la nouvelle
    # table : aucun client réel en production à ce jour (voir positioning.md), et
    # `scripts/seed_demo.py` reconfigure de toute façon le logo à chaque `make demo`.
    op.drop_table("entreprise")

    op.add_column("utilisateurs", sa.Column("entreprise_id", sa.UUID(), nullable=True))
    op.execute(
        sa.text("UPDATE utilisateurs SET entreprise_id = :entreprise_id").bindparams(
            entreprise_id=_ENTREPRISE_DEMO_ID
        )
    )
    op.create_foreign_key(
        "fk_utilisateurs_entreprise_id_entreprises",
        "utilisateurs",
        "entreprises",
        ["entreprise_id"],
        ["id"],
    )
    op.create_index(
        op.f("ix_utilisateurs_entreprise_id"), "utilisateurs", ["entreprise_id"]
    )
    op.create_check_constraint(
        "ck_utilisateur_entreprise_coherente_avec_role",
        "utilisateurs",
        "(role = 'ADMIN' AND entreprise_id IS NULL) OR "
        "(role <> 'ADMIN' AND entreprise_id IS NOT NULL)",
    )

    for table in _TABLES_ENTREPRISE_SIMPLE:
        _ajouter_colonne_entreprise_id_backfillee(table)

    # `date` seule ne suffit plus à garantir l'unicité : deux entreprises doivent pouvoir avoir
    # chacune une journée à la même date (voir phase 24).
    op.drop_constraint("uq_journee_date", "journees", type_="unique")
    op.create_unique_constraint(
        "uq_journee_entreprise_date", "journees", ["entreprise_id", "date"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_journee_entreprise_date", "journees", type_="unique")
    op.create_unique_constraint("uq_journee_date", "journees", ["date"])

    for table in reversed(_TABLES_ENTREPRISE_SIMPLE):
        op.drop_constraint(f"fk_{table}_entreprise_id_entreprises", table, type_="foreignkey")
        op.drop_index(op.f(f"ix_{table}_entreprise_id"), table_name=table)
        op.drop_column(table, "entreprise_id")

    op.drop_constraint(
        "ck_utilisateur_entreprise_coherente_avec_role", "utilisateurs", type_="check"
    )
    op.drop_constraint(
        "fk_utilisateurs_entreprise_id_entreprises", "utilisateurs", type_="foreignkey"
    )
    op.drop_index(op.f("ix_utilisateurs_entreprise_id"), table_name="utilisateurs")
    op.drop_column("utilisateurs", "entreprise_id")

    op.create_table(
        "entreprise",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("logo", sa.LargeBinary(), nullable=True),
        sa.Column("logo_type_mime", sa.String(length=50), nullable=True),
        sa.Column(
            "modifie_le",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.drop_table("entreprises")
