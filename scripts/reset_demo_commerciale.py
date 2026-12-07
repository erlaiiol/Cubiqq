"""Réinitialise la base pointée par `CUBIQQ_DATABASE_URL` sans jamais couper l'API qui tourne
dessus (voir Makefile, cible `demo-commerciale`, et
docs/phase/phase-39-demo-virtuelle-commerciale.md).

Contrairement à `make demo-down && make demo` (qui tue l'API pour pouvoir faire un `DROP
DATABASE`), la démo commerciale garde l'API, le web manager et l'app mobile branchés en continu
pendant toute la présentation : ce script vide donc les tables applicatives en place (`TRUNCATE
... CASCADE`, connexions de l'API inchangées) puis rejoue `scripts/seed_demo.py` tel quel, pour
que le bouton de réinitialisation de la page de pilotage boucle le parcours sans redémarrage
manuel en ligne de commande.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text  # noqa: E402

# `api.models` importé pour son seul effet de bord : enregistrer toutes les classes ORM sur
# `Base.metadata` (sans cet import, `Base.metadata.sorted_tables` est vide et le TRUNCATE
# ci-dessous ne porte sur aucune table).
from api import models  # noqa: E402,F401
from api.database import Base, SessionLocal  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent


def _vider_tables() -> None:
    noms_tables = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    db = SessionLocal()
    try:
        db.execute(text(f"TRUNCATE TABLE {noms_tables} RESTART IDENTITY CASCADE"))
        db.commit()
    finally:
        db.close()


def reset() -> None:
    _vider_tables()
    subprocess.run(
        [sys.executable, str(RACINE / "scripts" / "seed_demo.py")],
        env=os.environ,
        check=True,
    )


if __name__ == "__main__":
    reset()
