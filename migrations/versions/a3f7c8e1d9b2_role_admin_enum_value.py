"""role admin enum value

Revision ID: a3f7c8e1d9b2
Revises: b494aad5af58
Create Date: 2026-09-17 10:07:45.365485

Séparée de la migration principale de la
[phase 24](../../docs/phase/phase-24-multi-tenant-fondations.md) (`763597bf6f73`) : Postgres
interdit d'utiliser une valeur d'ENUM nouvellement ajoutée (ici `ADMIN`) dans la même
transaction que celle qui l'a ajoutée — la contrainte `ck_utilisateur_entreprise_coherente_avec_role`
qui la référence doit donc être créée dans une transaction ultérieure, d'où cette migration
dédiée exécutée avant.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = 'a3f7c8e1d9b2'
down_revision: str | None = 'b494aad5af58'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    op.execute("ALTER TYPE roleutilisateur ADD VALUE IF NOT EXISTS 'ADMIN'")


def downgrade() -> None:
    # Postgres ne permet pas de retirer une valeur d'un type ENUM sans le recréer entièrement —
    # accepté comme limite du downgrade (voir `763597bf6f73`, même remarque).
    pass
