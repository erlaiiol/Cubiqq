"""incident piece jointe enum value

Revision ID: ccdae1025196
Revises: b5ed72a89883
Create Date: 2026-09-19 20:04:30.000000

Séparée de la migration précédente (`b5ed72a89883`) par prudence, même principe que
`a3f7c8e1d9b2` en [phase 24](../../docs/phase/phase-24-multi-tenant-fondations.md) : la table
`incidents_operationnels` existe désormais (voir
[phase 34](../../docs/phase/phase-34-journal-incidents-operationnels.md)), `INCIDENT` peut donc
rejoindre `typeentitepiecejointe` (voir [phase 33](../../docs/phase/phase-33-pieces-jointes-generiques.md)).
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = 'ccdae1025196'
down_revision: str | None = 'b5ed72a89883'
branch_labels: Sequence[str] | str | None = None
depends_on: Sequence[str] | str | None = None


def upgrade() -> None:
    op.execute("ALTER TYPE typeentitepiecejointe ADD VALUE IF NOT EXISTS 'INCIDENT'")


def downgrade() -> None:
    # Postgres ne permet pas de retirer une valeur d'un type ENUM sans le recréer entièrement —
    # accepté comme limite du downgrade (même remarque que `a3f7c8e1d9b2`).
    pass
