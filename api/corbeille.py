"""Mécanisme de corbeille partagé par les ressources de la
[phase 6](../docs/phase/phase-6-missions-trajets.md) (Journée, Employé, Mission, Trajet,
Arrêt, Tâche) : la suppression via l'API est toujours une mise à jour de `supprime_le`,
jamais un `DELETE` SQL réel — restauration possible sous 7 jours, purge physique réservée au
script `scripts/purger_corbeille.py`.

Regroupé ici plutôt que dupliqué dans chaque router car la cascade traverse plusieurs tables
à la fois (Journée → Missions → Trajets → Arrêts/Tâches) — contrairement aux petits helpers
`_get_ou_404` qui, eux, restent dupliqués par ressource comme ailleurs dans l'API (voir
`api/routers/blocs.py`/`camions.py`).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from api.models import Arret, Mission, Tache, Trajet

DELAI_RESTAURATION = timedelta(days=7)


def marquer_cascade_trajet(
    db: Session, trajet_id: uuid.UUID, ancien: datetime | None, nouveau: datetime | None
) -> None:
    """Répercute une mise/sortie de corbeille d'un trajet sur ses arrêts et tâches —
    uniquement ceux dont `supprime_le` vaut actuellement `ancien` (voir
    [phase 12](../docs/phase/phase-12-securite-fiabilite.md)) : une mise à la corbeille ne
    touche que les enfants encore actifs (`ancien=None`), une restauration ne touche que ceux
    supprimés exactement au même instant que le parent (`ancien=`son ancien `supprime_le`) —
    jamais un enfant supprimé indépendamment, avant la suppression du parent. Sans ce filtre,
    restaurer un parent résuscitait à tort un enfant qu'un utilisateur avait délibérément
    supprimé plus tôt (bug constaté et corrigé en phase 12).
    """
    db.execute(
        update(Arret)
        .where(Arret.trajet_id == trajet_id, Arret.supprime_le == ancien)
        .values(supprime_le=nouveau)
    )
    db.execute(
        update(Tache)
        .where(Tache.trajet_id == trajet_id, Tache.supprime_le == ancien)
        .values(supprime_le=nouveau)
    )


def marquer_cascade_mission(
    db: Session, mission_id: uuid.UUID, ancien: datetime | None, nouveau: datetime | None
) -> None:
    """Répercute une mise/sortie de corbeille d'une mission sur ses trajets, et
    transitivement leurs arrêts/tâches — même principe de filtrage par `ancien` que
    `marquer_cascade_trajet`, y compris pour la récursion (seuls les trajets réellement
    concernés par ce cascade, pas tous les trajets de la mission).
    """
    trajet_ids = list(
        db.scalars(
            select(Trajet.id).where(
                Trajet.mission_id == mission_id, Trajet.supprime_le == ancien
            )
        )
    )
    db.execute(
        update(Trajet)
        .where(Trajet.mission_id == mission_id, Trajet.supprime_le == ancien)
        .values(supprime_le=nouveau)
    )
    for trajet_id in trajet_ids:
        marquer_cascade_trajet(db, trajet_id, ancien, nouveau)


def marquer_cascade_journee(
    db: Session, journee_id: uuid.UUID, ancien: datetime | None, nouveau: datetime | None
) -> None:
    """Répercute une mise/sortie de corbeille d'une journée sur ses missions, et
    transitivement leurs trajets/arrêts/tâches — même principe de filtrage par `ancien` que
    `marquer_cascade_trajet`.
    """
    mission_ids = list(
        db.scalars(
            select(Mission.id).where(
                Mission.journee_id == journee_id, Mission.supprime_le == ancien
            )
        )
    )
    db.execute(
        update(Mission)
        .where(Mission.journee_id == journee_id, Mission.supprime_le == ancien)
        .values(supprime_le=nouveau)
    )
    for mission_id in mission_ids:
        marquer_cascade_mission(db, mission_id, ancien, nouveau)
