"""Purge physiquement les ressources de la corbeille (Journée/Employé/Mission/Trajet/Arrêt/
Tâche, voir [phase 6](../docs/phase/phase-6-missions-trajets.md) ; Bloc, voir
[phase 7](../docs/phase/phase-7-cycle-vie-blocs.md)) dont `supprime_le` date de plus de 7 jours
(`api.corbeille.DELAI_RESTAURATION`).

Action explicite et manuelle uniquement (voir Makefile, cible `purger-corbeille`) — jamais de
purge automatique/planifiée, conformément au principe déjà acté en
[phase 7](../docs/phase/phase-7-cycle-vie-blocs.md) : une purge est toujours une action
délibérée, jamais un effet de bord silencieux. Aucune infrastructure de tâche planifiée
n'existe pour ce projet à ce stade — ce script est fait pour être lancé à la main (ou par une
tâche planifiée externe, hors périmètre de cette phase).

Ordre de suppression enfants → parents : les FK des tables de la corbeille n'ont pas
d'`ondelete=CASCADE` (voir `api/models.py`) — c'est un garde-fou volontaire qui ferait échouer
ce script avec une erreur d'intégrité si l'ordre ci-dessous était incorrect.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime
from typing import Any, cast

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import CursorResult, delete  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from api.corbeille import DELAI_RESTAURATION  # noqa: E402
from api.database import SessionLocal  # noqa: E402
from api.models import Arret, BlocORM, Employe, Journee, Mission, Tache, Trajet  # noqa: E402

_Modele = Arret | BlocORM | Employe | Journee | Mission | Tache | Trajet


def _purger(db: Session, modele: type[_Modele]) -> int:
    seuil = datetime.now(UTC) - DELAI_RESTAURATION
    resultat = cast(
        "CursorResult[Any]",
        db.execute(
            delete(modele).where(modele.supprime_le.is_not(None), modele.supprime_le < seuil)
        ),
    )
    return resultat.rowcount


def main() -> None:
    db = SessionLocal()
    try:
        # Enfants avant parents : taches/arrets avant trajets, trajets avant missions,
        # missions avant journees. Employe et Bloc sont indépendants des autres (pas de FK
        # entrante) — `tache_blocs.bloc_id` a déjà `ondelete=CASCADE`, purger un bloc nettoie
        # ses liens résiduels sans action supplémentaire.
        nb_taches = _purger(db, Tache)
        nb_arrets = _purger(db, Arret)
        nb_trajets = _purger(db, Trajet)
        nb_missions = _purger(db, Mission)
        nb_journees = _purger(db, Journee)
        nb_employes = _purger(db, Employe)
        nb_blocs = _purger(db, BlocORM)
        db.commit()

        print(
            f"Purgé : {nb_journees} journée(s), {nb_employes} employé(s), "
            f"{nb_missions} mission(s), {nb_trajets} trajet(s), {nb_arrets} arrêt(s), "
            f"{nb_taches} tâche(s), {nb_blocs} bloc(s)."
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
