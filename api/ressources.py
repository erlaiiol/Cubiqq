"""Avertissements informatifs (jamais bloquants) sur l'aptitude/la disponibilité des
ressources affectées à une mission ou une tâche (voir
[phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md)) — même principe que
`api/stock_produits.py::avertissements_rupture_pour_tache` (phase 18) : calculé au moment de
la lecture, jamais persisté, jamais un motif de rejet côté serveur.
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models import (
    CamionORM,
    Employe,
    HabiliteEmploye,
    IndisponibiliteEmploye,
    Journee,
    Mission,
    StatutCamion,
    Tache,
)
from api.stock_produits import journee_date_de_la_tache


def avertissements_camion(camion: CamionORM) -> list[str]:
    """Un camion en maintenance/hors service reste sélectionnable (jamais de blocage dur,
    voir la décision actée en phase 31) mais produit un avertissement visible."""
    if camion.statut == StatutCamion.EN_SERVICE:
        return []
    libelle = "en maintenance" if camion.statut == StatutCamion.EN_MAINTENANCE else "hors service"
    return [f'Le camion "{camion.nom}" est {libelle}.']


def avertissements_employe(
    db: Session, entreprise_id: uuid.UUID, employe: Employe, a_la_date: date
) -> list[str]:
    """Indisponibilité déclarée couvrant `a_la_date`, et habilitations déjà expirées à cette
    date — un employé peut avoir plusieurs habilitations expirées, chacune produit sa propre
    ligne (pas de résumé agrégé, pour rester exploitable au cas par cas sur le terrain)."""
    avertissements: list[str] = []

    indisponibilite = db.scalar(
        select(IndisponibiliteEmploye).where(
            IndisponibiliteEmploye.entreprise_id == entreprise_id,
            IndisponibiliteEmploye.employe_id == employe.id,
            IndisponibiliteEmploye.debut_le <= a_la_date,
            IndisponibiliteEmploye.fin_le >= a_la_date,
        )
    )
    if indisponibilite is not None:
        avertissements.append(
            f'{employe.nom} est déclaré indisponible le {a_la_date.isoformat()}.'
        )

    habilitations_expirees = db.scalars(
        select(HabiliteEmploye).where(
            HabiliteEmploye.entreprise_id == entreprise_id,
            HabiliteEmploye.employe_id == employe.id,
            HabiliteEmploye.expire_le.is_not(None),
            HabiliteEmploye.expire_le < a_la_date,
        )
    ).all()
    for habilitation in habilitations_expirees:
        assert habilitation.expire_le is not None
        avertissements.append(
            f'L\'habilitation "{habilitation.libelle}" de {employe.nom} a expiré le '
            f'{habilitation.expire_le.isoformat()}.'
        )
    return avertissements


def avertissements_affectation_mission(
    db: Session, entreprise_id: uuid.UUID, mission: Mission
) -> list[str]:
    """Voir [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md) — pas de
    camion ici : les camions se rattachent aux tâches individuelles, pas à la mission (voir
    `Mission`)."""
    journee = db.get(Journee, mission.journee_id)
    assert journee is not None
    avertissements: list[str] = []
    for employe in mission.employes:
        avertissements.extend(avertissements_employe(db, entreprise_id, employe, journee.date))
    return avertissements


def avertissements_affectation_tache(
    db: Session, entreprise_id: uuid.UUID, tache: Tache
) -> list[str]:
    avertissements: list[str] = []
    camion = db.get(CamionORM, tache.camion_id)
    if camion is not None:
        avertissements.extend(avertissements_camion(camion))
    if tache.execute_par_id is not None:
        employe = db.get(Employe, tache.execute_par_id)
        if employe is not None:
            date_reference = journee_date_de_la_tache(db, tache)
            avertissements.extend(
                avertissements_employe(db, entreprise_id, employe, date_reference)
            )
    return avertissements
