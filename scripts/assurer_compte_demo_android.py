"""Garantit l'existence du compte démo dédié à `make demo-android`/`demo-android-tethered`
(rôle EMPLOYE, voir [phase 37](../docs/phase/phase-37-recentrage-app-mobile-worker.md)) sur la
base de démo pointée par `CUBIQQ_DATABASE_URL`, sans dépendre d'un rejeu complet de
`scripts/seed_demo.py::main` — ce dernier n'est pas idempotent au-delà du compte/de l'entreprise
(voir son docstring) et ne doit donc être rejoué que sur une base de démo fraîchement créée.
Une base de démo existante (cas courant : elle a été créée avant cette phase, ou réutilisée
d'une session à l'autre) doit pouvoir malgré tout gagner ce compte sans dupliquer le reste des
données de démo — c'est le seul rôle de ce script, appelé inconditionnellement par les deux
cibles, contrairement à `seed_demo.py` qui n'est appelé que pour peupler une base neuve.

Usage :
    uv run python scripts/assurer_compte_demo_android.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api.database import SessionLocal  # noqa: E402
from scripts.seed_demo import (  # noqa: E402
    DEMO_ANDROID_EMAIL,
    _creer_entreprise_demo,
    _creer_utilisateur_demo_employe,
)


def main() -> None:
    db = SessionLocal()
    try:
        entreprise = _creer_entreprise_demo(db)
        _creer_utilisateur_demo_employe(db, entreprise.id)
        db.commit()
        print(f"Compte démo Android (employé) prêt : {DEMO_ANDROID_EMAIL}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
