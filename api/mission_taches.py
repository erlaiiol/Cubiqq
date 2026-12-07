"""Traversée trajets → tâches d'une mission, partagée par plusieurs modules (dérivation de
calcul, transitions de mission, validation de purge — voir
[phase 7](../docs/phase/phase-7-cycle-vie-blocs.md)). Regroupé ici plutôt que dupliqué 3 fois,
même justification que `api/corbeille.py` en [phase 6](../docs/phase/phase-6-missions-trajets.md).
"""

from __future__ import annotations

import itertools
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models import Arret, Tache, Trajet, TypeTache


def taches_actives_de_la_mission(db: Session, mission_id: uuid.UUID) -> list[Tache]:
    trajets = list(
        db.scalars(
            select(Trajet)
            .where(Trajet.mission_id == mission_id, Trajet.supprime_le.is_(None))
            .order_by(Trajet.cree_le)
        )
    )
    taches: list[Tache] = []
    for trajet in trajets:
        taches.extend(
            db.scalars(
                select(Tache)
                .where(Tache.trajet_id == trajet.id, Tache.supprime_le.is_(None))
                .order_by(Tache.rang)
            )
        )
    return taches


def blocs_par_type_tache_de_la_mission(
    db: Session, mission_id: uuid.UUID
) -> dict[uuid.UUID, set[TypeTache]]:
    """Pour chaque bloc actif (hors corbeille) référencé par au moins une tâche active de la
    mission, l'ensemble des types de tâche qui le référencent — sert à dériver le statut final
    d'un bloc à la clôture d'une mission et à valider une demande de purge (voir
    [phase 7](../docs/phase/phase-7-cycle-vie-blocs.md)).
    """
    resultat: dict[uuid.UUID, set[TypeTache]] = {}
    for tache in taches_actives_de_la_mission(db, mission_id):
        for bloc in tache.blocs:
            if bloc.supprime_le is not None:
                continue
            resultat.setdefault(bloc.id, set()).add(tache.type_tache)
    return resultat


@dataclass(frozen=True)
class EtapeChargement:
    """Un point de la mission où la composition du chargement change : un chargement/
    déchargement hors arrêt (départ/fin de trajet), ou un arrêt (dépôt et/ou récupération) —
    voir [phase 11](../docs/phase/phase-11-rejeu-trajet.md). `blocs_a_bord` est l'état cumulé
    des blocs présents dans le camion juste après cette étape.
    """

    libelle: str
    arret_id: uuid.UUID | None
    blocs_a_bord: frozenset[uuid.UUID]


def etapes_de_la_mission(db: Session, mission_id: uuid.UUID) -> list[EtapeChargement]:
    """Rejeu chronologique du chargement d'une mission, arrêt par arrêt (voir
    [phase 11](../docs/phase/phase-11-rejeu-trajet.md)) — sert au rejeu visuel ("swipe") dans
    l'app, et à dériver `sequence_retrait_de_la_mission` pour le moteur.

    Regroupe les tâches consécutives partageant le même `arret_id` (`None` inclus, pour un
    chargement/déchargement hors arrêt) en une seule étape. Suppose que les tâches d'un même
    arrêt sont adjacentes en rang — cas normal d'une tournée réelle où les arrêts sont saisis
    dans leur ordre physique de passage ; un ordre de rangs pathologique (rangs d'un même
    arrêt non adjacents) produirait deux étapes distinctes pour cet arrêt, même simplification
    assumée qu'en [phase 6](../docs/phase/phase-6-missions-trajets.md) pour `ordre_destinations`.

    Un bloc est considéré à bord dès le départ sauf si sa toute première apparition dans les
    tâches de la mission est une récupération (auquel cas il rejoint le chargement plus tard,
    à cette étape) : une tâche de chargement ne référence pas toujours explicitement ses
    blocs en pratique (voir `api/tests/test_calculs.py::_construire_mission_avec_taches`), le
    dépôt/la récupération restent la source de vérité sur l'affiliation bloc↔tâche. Une
    première étape "Départ" reflète toujours cet état initial, avant tout arrêt — sans elle,
    un bloc déjà à bord et déposé dès le tout premier arrêt (aucune tâche de chargement
    explicite avant) ne serait jamais visible dans aucune étape du rejeu.
    """
    taches = taches_actives_de_la_mission(db, mission_id)

    premiere_apparition: dict[uuid.UUID, TypeTache] = {}
    for tache in taches:
        for bloc in tache.blocs:
            if bloc.supprime_le is None and bloc.id not in premiere_apparition:
                premiere_apparition[bloc.id] = tache.type_tache

    a_bord: set[uuid.UUID] = {
        bloc_id
        for bloc_id, type_tache in premiere_apparition.items()
        if type_tache != TypeTache.RECUPERATION
    }
    etapes: list[EtapeChargement] = [
        EtapeChargement(libelle="Départ", arret_id=None, blocs_a_bord=frozenset(a_bord))
    ]
    for arret_id, iterateur_groupe in itertools.groupby(taches, key=lambda t: t.arret_id):
        groupe = list(iterateur_groupe)
        for tache in groupe:
            bloc_ids = {bloc.id for bloc in tache.blocs if bloc.supprime_le is None}
            if tache.type_tache in (TypeTache.CHARGEMENT, TypeTache.RECUPERATION):
                a_bord |= bloc_ids
            else:  # DEPOT, DECHARGEMENT
                a_bord -= bloc_ids
        if arret_id is not None:
            arret = db.get(Arret, arret_id)
            assert arret is not None
            libelle = arret.libelle
        else:
            libelle = (
                "Chargement" if groupe[0].type_tache == TypeTache.CHARGEMENT else "Déchargement"
            )
        etapes.append(
            EtapeChargement(libelle=libelle, arret_id=arret_id, blocs_a_bord=frozenset(a_bord))
        )
    return etapes


def sequence_retrait_de_la_mission(
    etapes: list[EtapeChargement],
) -> list[frozenset[uuid.UUID]]:
    """Blocs qui quittent le chargement à chaque étape, dans l'ordre — dérivé de
    `etapes_de_la_mission` par simple différence d'ensembles consécutifs, pas une seconde
    traversée des tâches. Sert au moteur à préférer un rangement accessible sans devoir
    déplacer un bloc qui reste plus longtemps à bord (voir
    [phase 9](../docs/phase/phase-9-optimisations-avancees.md) pour le même principe de
    préférence souple, jamais bloquante, appliqué aux essieux).
    """
    a_bord_precedent: frozenset[uuid.UUID] = frozenset()
    sequence: list[frozenset[uuid.UUID]] = []
    for etape in etapes:
        sequence.append(a_bord_precedent - etape.blocs_a_bord)
        a_bord_precedent = etape.blocs_a_bord
    return sequence
