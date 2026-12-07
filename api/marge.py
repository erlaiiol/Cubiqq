"""Coûts d'exploitation et marge dérivée d'un trajet/mission (voir
[phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) — miroir de
`api/valorisation.py` : jamais stocké, calculé à la demande à partir des coûts déjà figés sur
chaque `Tache` exécutée (voir [phase 30](../docs/phase/phase-30-historisation-prix.md) pour le
même principe appliqué au prix produit), des frais divers du trajet, et des incidents
opérationnels chiffrés (voir
[phase 34](../docs/phase/phase-34-journal-incidents-operationnels.md)) — jamais relu en direct
depuis `CamionORM`/`Employe`.

Une tâche sans `debute_le`/`termine_le` (pas encore exécutée) est exclue du coût — la marge
d'un trajet/d'une mission en cours ne peut porter que sur ce qui a réellement eu lieu.
"""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.mission_taches import taches_actives_de_la_mission
from api.models import (
    DeclarationPerteORM,
    FraisTrajetORM,
    IncidentOperationnelORM,
    StatutValidationTerrain,
    Tache,
    Trajet,
)
from api.valorisation import valeur_mission, valeur_trajet


def cout_taches(db: Session, taches: list[Tache]) -> float:
    """Coût camion (fixe + variable × distance du trajet de la tâche) et main d'œuvre (durée
    réelle × taux horaire), tous deux figés sur chaque tâche à son exécution — réutilisable
    pour un ensemble de tâches arbitraire (ex. celles d'un client, voir
    `api/historique_client.py`), pas seulement celles d'un trajet/d'une mission."""
    total = 0.0
    for tache in taches:
        if tache.debute_le is None or tache.termine_le is None:
            continue
        if tache.cout_camion_fixe_journalier_eur is not None:
            total += float(tache.cout_camion_fixe_journalier_eur)
        if tache.cout_camion_par_km_eur is not None:
            trajet = db.get(Trajet, tache.trajet_id)
            if trajet is not None and trajet.distance_km is not None:
                total += float(tache.cout_camion_par_km_eur) * float(trajet.distance_km)
        if tache.cout_horaire_execution_eur is not None:
            duree_h = (tache.termine_le - tache.debute_le).total_seconds() / 3600
            total += duree_h * float(tache.cout_horaire_execution_eur)
    return total


def frais_divers_trajet(db: Session, trajet_id: uuid.UUID) -> float:
    total = db.scalar(
        select(func.coalesce(func.sum(FraisTrajetORM.montant_eur), 0)).where(
            FraisTrajetORM.trajet_id == trajet_id
        )
    )
    return float(total or 0)


def cout_incidents_trajet(db: Session, trajet_id: uuid.UUID) -> float:
    """Coûts estimés (voir [phase 34](../docs/phase/phase-34-journal-incidents-operationnels.md))
    des incidents rattachés directement au trajet, ou à une de ses tâches — rattachement non
    ambigu à ce trajet précis. Les incidents rattachés à un Camion ou un Bloc sont exclus : un
    camion/bloc n'appartient pas à un trajet unique (utilisé sur plusieurs trajets dans le
    temps), les y inclure inventerait une clé de répartition arbitraire (même logique que
    l'exclusion des frais divers de la marge client, [phase 32](
    ../docs/phase/phase-32-couts-exploitation-marge.md)). Seul un incident `VALIDEE` compte (voir
    [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md)) — orthogonal à
    `supprime_le` (corbeille) : les deux conditions s'appliquent, un incident doit être à la fois
    hors corbeille ET `VALIDEE`."""
    tache_ids = select(Tache.id).where(Tache.trajet_id == trajet_id)
    total = db.scalar(
        select(func.coalesce(func.sum(IncidentOperationnelORM.cout_estime_eur), 0)).where(
            IncidentOperationnelORM.supprime_le.is_(None),
            IncidentOperationnelORM.statut == StatutValidationTerrain.VALIDEE,
            (IncidentOperationnelORM.trajet_id == trajet_id)
            | (IncidentOperationnelORM.tache_id.in_(tache_ids)),
        )
    )
    return float(total or 0)


def cout_incidents_mission_directs(db: Session, mission_id: uuid.UUID) -> float:
    """Coûts estimés des incidents rattachés directement à la mission (pas à un de ses trajets,
    déjà couverts par `cout_incidents_trajet`). Seul un incident `VALIDEE` compte, voir
    `cout_incidents_trajet` ci-dessus."""
    total = db.scalar(
        select(func.coalesce(func.sum(IncidentOperationnelORM.cout_estime_eur), 0)).where(
            IncidentOperationnelORM.mission_id == mission_id,
            IncidentOperationnelORM.supprime_le.is_(None),
            IncidentOperationnelORM.statut == StatutValidationTerrain.VALIDEE,
        )
    )
    return float(total or 0)


def cout_pertes_trajet(db: Session, trajet_id: uuid.UUID) -> float:
    """Coûts figés (voir
    [phase 40](../docs/phase/phase-40-declaration-perte-produit.md)) des déclarations de perte
    validées rattachées à une tâche de ce trajet — une `DeclarationPerteORM` n'est jamais
    rattachée qu'à une `Tache` (jamais directement à un trajet/une mission, contrairement aux
    incidents), donc pas de variante "rattachée directement au trajet" ici, contrairement à
    `cout_incidents_trajet`. Seul `VALIDEE` compte : `DECLAREE` n'a pas encore d'effet, `REJETEE`
    n'en aura jamais (pas de `supprime_le` sur cette entité, voir `api/models.py`)."""
    tache_ids = select(Tache.id).where(Tache.trajet_id == trajet_id)
    total = db.scalar(
        select(func.coalesce(func.sum(DeclarationPerteORM.cout_total_eur), 0)).where(
            DeclarationPerteORM.statut == StatutValidationTerrain.VALIDEE,
            DeclarationPerteORM.tache_id.in_(tache_ids),
        )
    )
    return float(total or 0)


def cout_trajet(db: Session, trajet_id: uuid.UUID) -> float:
    taches = list(
        db.scalars(
            select(Tache).where(Tache.trajet_id == trajet_id, Tache.supprime_le.is_(None))
        )
    )
    return (
        cout_taches(db, taches)
        + frais_divers_trajet(db, trajet_id)
        + cout_incidents_trajet(db, trajet_id)
        + cout_pertes_trajet(db, trajet_id)
    )


def cout_mission(db: Session, mission_id: uuid.UUID) -> float:
    taches = taches_actives_de_la_mission(db, mission_id)
    trajet_ids = {tache.trajet_id for tache in taches}
    return (
        cout_taches(db, taches)
        + sum(frais_divers_trajet(db, trajet_id) for trajet_id in trajet_ids)
        + sum(cout_incidents_trajet(db, trajet_id) for trajet_id in trajet_ids)
        + cout_incidents_mission_directs(db, mission_id)
        + sum(cout_pertes_trajet(db, trajet_id) for trajet_id in trajet_ids)
    )


def marge_trajet(db: Session, trajet_id: uuid.UUID) -> float:
    return valeur_trajet(db, trajet_id) - cout_trajet(db, trajet_id)


def marge_mission(db: Session, mission_id: uuid.UUID) -> float:
    return valeur_mission(db, mission_id) - cout_mission(db, mission_id)
