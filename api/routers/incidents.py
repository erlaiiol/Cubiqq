"""Endpoints CRUD pour le journal d'incidents opérationnels (voir
[phase 34](../../docs/phase/phase-34-journal-incidents-operationnels.md)) — symétrique du
journal d'observations Client/Lieu de la
[phase 28](../../docs/phase/phase-28-clients-contraintes-trajet.md), côté exécution
(Mission/Trajet/Tâche/Camion/Bloc). Contrairement à Observation/FraisTrajet (faits constatés,
jamais modifiés), un incident reste éditable et passe par la corbeille comme les autres
ressources opérationnelles — un incident peut être corrigé (mauvaise catégorie, coût estimé
affiné) sans perdre son historique.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.corbeille import DELAI_RESTAURATION
from api.database import get_db
from api.models import (
    BlocORM,
    CamionORM,
    IncidentOperationnelORM,
    Mission,
    RoleUtilisateur,
    StatutValidationTerrain,
    Tache,
    Trajet,
    Utilisateur,
)
from api.schemas import IncidentOperationnelEcriture, IncidentOperationnelLecture, RejetEcriture
from api.security import exiger_role
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/incidents", tags=["incidents"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)
# Capture terrain (voir [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md))
# — ouverture ciblée au rôle `EMPLOYE`, seulement pour la création d'un incident ; PUT/DELETE/
# restaurer restent réservés à `_peut_ecrire` ci-dessus, inchangés.
_peut_creer_capture = exiger_role(RoleUtilisateur.EMPLOYE, RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def _mission_existe(db: Session, entreprise_id: uuid.UUID, entite_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(Mission.id).where(
                Mission.id == entite_id, Mission.entreprise_id == entreprise_id
            )
        )
        is not None
    )


def _trajet_existe(db: Session, entreprise_id: uuid.UUID, entite_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(Trajet.id).where(
                Trajet.id == entite_id, Trajet.entreprise_id == entreprise_id
            )
        )
        is not None
    )


def _tache_existe(db: Session, entreprise_id: uuid.UUID, entite_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(Tache.id).where(Tache.id == entite_id, Tache.entreprise_id == entreprise_id)
        )
        is not None
    )


def _camion_existe(db: Session, entreprise_id: uuid.UUID, entite_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(CamionORM.id).where(
                CamionORM.id == entite_id, CamionORM.entreprise_id == entreprise_id
            )
        )
        is not None
    )


def _bloc_existe(db: Session, entreprise_id: uuid.UUID, entite_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(BlocORM.id).where(
                BlocORM.id == entite_id, BlocORM.entreprise_id == entreprise_id
            )
        )
        is not None
    )


# Pas de contrainte FK unique exploitable pour valider "laquelle des cinq colonnes est
# renseignée existe bien" en une requête — la cohérence de rattachement (exactement une, voir
# `IncidentOperationnelEcriture`) est déjà garantie par Pydantic ; ici on vérifie seulement que
# l'entité désignée existe et appartient au tenant courant, jamais supposé.
_VERIFICATEURS: tuple[
    tuple[str, Callable[[Session, uuid.UUID, uuid.UUID], bool], str], ...
] = (
    ("mission_id", _mission_existe, "Mission"),
    ("trajet_id", _trajet_existe, "Trajet"),
    ("tache_id", _tache_existe, "Tâche"),
    ("camion_id", _camion_existe, "Camion"),
    ("bloc_id", _bloc_existe, "Bloc"),
)


def _verifier_rattachement_ou_404(
    db: Session, entreprise_id: uuid.UUID, donnees: IncidentOperationnelEcriture
) -> None:
    for champ, verificateur, nom in _VERIFICATEURS:
        entite_id = getattr(donnees, champ)
        if entite_id is not None and not verificateur(db, entreprise_id, entite_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=f"{nom} introuvable."
            )


def _get_ou_404(
    db: Session, entreprise_id: uuid.UUID, incident_id: uuid.UUID
) -> IncidentOperationnelORM:
    incident = db.scalar(
        select(IncidentOperationnelORM).where(
            IncidentOperationnelORM.id == incident_id,
            IncidentOperationnelORM.entreprise_id == entreprise_id,
        )
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident introuvable.")
    return incident


@router.post("", response_model=IncidentOperationnelLecture, status_code=status.HTTP_201_CREATED)
def creer_incident(
    donnees: IncidentOperationnelEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_creer_capture),
) -> IncidentOperationnelORM:
    """Voir [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md), décision 5 —
    une saisie manager directe (comme avant cette phase) est créée `VALIDEE` d'emblée, jamais
    mise en attente d'elle-même."""
    _verifier_rattachement_ou_404(db, entreprise_id, donnees)
    statut = (
        StatutValidationTerrain.DECLAREE
        if utilisateur.role == RoleUtilisateur.EMPLOYE
        else StatutValidationTerrain.VALIDEE
    )
    incident = IncidentOperationnelORM(
        **donnees.model_dump(),
        entreprise_id=entreprise_id,
        cree_par_id=utilisateur.id,
        statut=statut,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return incident


@router.get("", response_model=list[IncidentOperationnelLecture])
def lister_incidents(
    mission_id: uuid.UUID | None = None,
    trajet_id: uuid.UUID | None = None,
    tache_id: uuid.UUID | None = None,
    camion_id: uuid.UUID | None = None,
    bloc_id: uuid.UUID | None = None,
    statut: StatutValidationTerrain | None = None,
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[IncidentOperationnelORM]:
    condition_corbeille = (
        IncidentOperationnelORM.supprime_le.is_not(None)
        if corbeille
        else IncidentOperationnelORM.supprime_le.is_(None)
    )
    conditions = [IncidentOperationnelORM.entreprise_id == entreprise_id, condition_corbeille]
    filtres = {
        "mission_id": mission_id,
        "trajet_id": trajet_id,
        "tache_id": tache_id,
        "camion_id": camion_id,
        "bloc_id": bloc_id,
    }
    for champ, valeur in filtres.items():
        if valeur is not None:
            conditions.append(getattr(IncidentOperationnelORM, champ) == valeur)
    if statut is not None:
        conditions.append(IncidentOperationnelORM.statut == statut)
    return list(
        db.scalars(
            select(IncidentOperationnelORM)
            .where(*conditions)
            .order_by(IncidentOperationnelORM.constate_le.desc())
        )
    )


@router.get("/{incident_id}", response_model=IncidentOperationnelLecture)
def lire_incident(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> IncidentOperationnelORM:
    return _get_ou_404(db, entreprise_id, incident_id)


@router.put("/{incident_id}", response_model=IncidentOperationnelLecture)
def modifier_incident(
    incident_id: uuid.UUID,
    donnees: IncidentOperationnelEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> IncidentOperationnelORM:
    incident = _get_ou_404(db, entreprise_id, incident_id)
    _verifier_rattachement_ou_404(db, entreprise_id, donnees)
    for champ, valeur in donnees.model_dump().items():
        setattr(incident, champ, valeur)
    db.commit()
    db.refresh(incident)
    return incident


@router.delete("/{incident_id}", response_model=IncidentOperationnelLecture)
def mettre_a_la_corbeille(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> IncidentOperationnelORM:
    incident = _get_ou_404(db, entreprise_id, incident_id)
    if incident.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Cet incident est dans la corbeille."
        )
    incident.supprime_le = datetime.now(UTC)
    db.commit()
    db.refresh(incident)
    return incident


@router.post("/{incident_id}/restaurer", response_model=IncidentOperationnelLecture)
def restaurer_incident(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> IncidentOperationnelORM:
    incident = _get_ou_404(db, entreprise_id, incident_id)
    if incident.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - incident.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    incident.supprime_le = None
    db.commit()
    db.refresh(incident)
    return incident


@router.post("/{incident_id}/valider", response_model=IncidentOperationnelLecture)
def valider_incident(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> IncidentOperationnelORM:
    """Voir [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md) — purement un
    changement de statut : contrairement à `DeclarationPerteORM`, aucun coût/stock n'est figé ici
    (`cout_estime_eur` est déjà fixé à la création, voir `api/marge.py::cout_incidents_trajet`,
    qui ne compte que les incidents `VALIDEE`)."""
    incident = _get_ou_404(db, entreprise_id, incident_id)
    if incident.statut != StatutValidationTerrain.DECLAREE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seul un incident en attente peut être validé.",
        )
    incident.statut = StatutValidationTerrain.VALIDEE
    incident.valide_par_id = utilisateur.id
    incident.valide_le = datetime.now(UTC)
    db.commit()
    db.refresh(incident)
    return incident


@router.post("/{incident_id}/rejeter", response_model=IncidentOperationnelLecture)
def rejeter_incident(
    incident_id: uuid.UUID,
    donnees: RejetEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> IncidentOperationnelORM:
    """Un incident `REJETEE` reste consultable comme trace (jamais de corbeille automatique) —
    voir décision 4 de la [phase 40](../../docs/phase/phase-40-declaration-perte-produit.md),
    reprise par la phase 41."""
    incident = _get_ou_404(db, entreprise_id, incident_id)
    if incident.statut != StatutValidationTerrain.DECLAREE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seul un incident en attente peut être rejeté.",
        )
    incident.statut = StatutValidationTerrain.REJETEE
    incident.valide_par_id = utilisateur.id
    incident.valide_le = datetime.now(UTC)
    incident.commentaire_rejet = donnees.commentaire_rejet
    db.commit()
    db.refresh(incident)
    return incident
