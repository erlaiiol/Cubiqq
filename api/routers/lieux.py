"""Endpoints CRUD pour les lieux (voir
[phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md)) — l'emplacement physique où
on livre/récupère, la destination réelle rattachée à un `BlocORM`/`Arret` (voir
`api/routers/blocs.py`/`arrets.py`), distinct du [Client][api.routers.clients] relationnel.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.corbeille import DELAI_RESTAURATION
from api.database import get_db
from api.models import (
    LieuORM,
    ObservationLieuORM,
    RoleUtilisateur,
    StatutValidationTerrain,
    Tache,
    Utilisateur,
)
from api.routers.clients import get_client_ou_404
from api.routers.missions import get_mission_ou_404
from api.schemas import (
    LieuEcriture,
    LieuLecture,
    ObservationLieuEcriture,
    ObservationLieuLecture,
    RejetEcriture,
)
from api.security import exiger_role
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/lieux", tags=["lieux"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)
# Voir `api/routers/clients.py::_peut_creer_capture` — même ouverture ciblée au rôle `EMPLOYE`
# pour la création d'une observation (voir
# [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md)), jamais pour le CRUD
# Lieu lui-même.
_peut_creer_capture = exiger_role(RoleUtilisateur.EMPLOYE, RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def get_lieu_ou_404(db: Session, entreprise_id: uuid.UUID, lieu_id: uuid.UUID) -> LieuORM:
    """Réutilisé par `api/routers/blocs.py`/`arrets.py` pour valider `lieu_id`."""
    lieu = db.scalar(
        select(LieuORM).where(LieuORM.id == lieu_id, LieuORM.entreprise_id == entreprise_id)
    )
    if lieu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lieu introuvable.")
    return lieu


def _verifier_client_ou_404(db: Session, entreprise_id: uuid.UUID, donnees: LieuEcriture) -> None:
    """`client_id` optionnel (voir phase 28) — validé pour son existence et son tenant quand
    fourni, même précédent que `api/routers/blocs.py::_verifier_references_ou_404`."""
    if donnees.client_id is not None:
        get_client_ou_404(db, entreprise_id, donnees.client_id)


@router.post("", response_model=LieuLecture, status_code=status.HTTP_201_CREATED)
def creer_lieu(
    donnees: LieuEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> LieuORM:
    _verifier_client_ou_404(db, entreprise_id, donnees)
    lieu = LieuORM(**donnees.model_dump(), entreprise_id=entreprise_id)
    db.add(lieu)
    db.commit()
    db.refresh(lieu)
    return lieu


@router.get("", response_model=list[LieuLecture])
def lister_lieux(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[LieuORM]:
    condition = LieuORM.supprime_le.is_not(None) if corbeille else LieuORM.supprime_le.is_(None)
    return list(
        db.scalars(
            select(LieuORM)
            .where(LieuORM.entreprise_id == entreprise_id, condition)
            .order_by(LieuORM.nom)
        )
    )


@router.get("/{lieu_id}", response_model=LieuLecture)
def lire_lieu(
    lieu_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> LieuORM:
    return get_lieu_ou_404(db, entreprise_id, lieu_id)


@router.put("/{lieu_id}", response_model=LieuLecture)
def modifier_lieu(
    lieu_id: uuid.UUID,
    donnees: LieuEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> LieuORM:
    _verifier_client_ou_404(db, entreprise_id, donnees)
    lieu = get_lieu_ou_404(db, entreprise_id, lieu_id)
    for champ, valeur in donnees.model_dump().items():
        setattr(lieu, champ, valeur)
    db.commit()
    db.refresh(lieu)
    return lieu


@router.delete("/{lieu_id}", response_model=LieuLecture)
def mettre_a_la_corbeille(
    lieu_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> LieuORM:
    lieu = get_lieu_ou_404(db, entreprise_id, lieu_id)
    if lieu.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Ce lieu est dans la corbeille."
        )
    lieu.supprime_le = datetime.now(UTC)
    db.commit()
    db.refresh(lieu)
    return lieu


@router.post("/{lieu_id}/restaurer", response_model=LieuLecture)
def restaurer_lieu(
    lieu_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> LieuORM:
    lieu = get_lieu_ou_404(db, entreprise_id, lieu_id)
    if lieu.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - lieu.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    lieu.supprime_le = None
    db.commit()
    db.refresh(lieu)
    return lieu


def _get_tache_ou_404(db: Session, entreprise_id: uuid.UUID, tache_id: uuid.UUID) -> Tache:
    """Voir `api/routers/clients.py::_get_tache_ou_404` — aucune restriction de type de tâche."""
    tache = db.scalar(
        select(Tache).where(
            Tache.id == tache_id,
            Tache.entreprise_id == entreprise_id,
            Tache.supprime_le.is_(None),
        )
    )
    if tache is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tâche introuvable.")
    return tache


def _get_observation_lieu_ou_404(
    db: Session, entreprise_id: uuid.UUID, lieu_id: uuid.UUID, observation_id: uuid.UUID
) -> ObservationLieuORM:
    observation = db.scalar(
        select(ObservationLieuORM).where(
            ObservationLieuORM.id == observation_id,
            ObservationLieuORM.entreprise_id == entreprise_id,
            ObservationLieuORM.lieu_id == lieu_id,
        )
    )
    if observation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Observation introuvable."
        )
    return observation


@router.post(
    "/{lieu_id}/observations",
    response_model=ObservationLieuLecture,
    status_code=status.HTTP_201_CREATED,
)
def creer_observation_lieu(
    lieu_id: uuid.UUID,
    donnees: ObservationLieuEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_creer_capture),
) -> ObservationLieuORM:
    """Voir [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md), décision 5."""
    get_lieu_ou_404(db, entreprise_id, lieu_id)
    if donnees.mission_id is not None:
        get_mission_ou_404(db, entreprise_id, donnees.mission_id)
    if donnees.tache_id is not None:
        _get_tache_ou_404(db, entreprise_id, donnees.tache_id)
    statut = (
        StatutValidationTerrain.DECLAREE
        if utilisateur.role == RoleUtilisateur.EMPLOYE
        else StatutValidationTerrain.VALIDEE
    )
    observation = ObservationLieuORM(
        **donnees.model_dump(),
        lieu_id=lieu_id,
        entreprise_id=entreprise_id,
        cree_par_id=utilisateur.id,
        statut=statut,
    )
    db.add(observation)
    db.commit()
    db.refresh(observation)
    return observation


@router.get("/{lieu_id}/observations", response_model=list[ObservationLieuLecture])
def lister_observations_lieu(
    lieu_id: uuid.UUID,
    statut: StatutValidationTerrain | None = None,
    trajet_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[ObservationLieuORM]:
    get_lieu_ou_404(db, entreprise_id, lieu_id)
    conditions = [
        ObservationLieuORM.lieu_id == lieu_id,
        ObservationLieuORM.entreprise_id == entreprise_id,
    ]
    if statut is not None:
        conditions.append(ObservationLieuORM.statut == statut)
    if trajet_id is not None:
        tache_ids = select(Tache.id).where(Tache.trajet_id == trajet_id)
        conditions.append(ObservationLieuORM.tache_id.in_(tache_ids))
    return list(
        db.scalars(
            select(ObservationLieuORM)
            .where(*conditions)
            .order_by(ObservationLieuORM.constate_le.desc())
        )
    )


@router.post(
    "/{lieu_id}/observations/{observation_id}/valider",
    response_model=ObservationLieuLecture,
)
def valider_observation_lieu(
    lieu_id: uuid.UUID,
    observation_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> ObservationLieuORM:
    observation = _get_observation_lieu_ou_404(db, entreprise_id, lieu_id, observation_id)
    if observation.statut != StatutValidationTerrain.DECLAREE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seule une observation en attente peut être validée.",
        )
    observation.statut = StatutValidationTerrain.VALIDEE
    observation.valide_par_id = utilisateur.id
    observation.valide_le = datetime.now(UTC)
    db.commit()
    db.refresh(observation)
    return observation


@router.post(
    "/{lieu_id}/observations/{observation_id}/rejeter",
    response_model=ObservationLieuLecture,
)
def rejeter_observation_lieu(
    lieu_id: uuid.UUID,
    observation_id: uuid.UUID,
    donnees: RejetEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> ObservationLieuORM:
    observation = _get_observation_lieu_ou_404(db, entreprise_id, lieu_id, observation_id)
    if observation.statut != StatutValidationTerrain.DECLAREE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seule une observation en attente peut être rejetée.",
        )
    observation.statut = StatutValidationTerrain.REJETEE
    observation.valide_par_id = utilisateur.id
    observation.valide_le = datetime.now(UTC)
    observation.commentaire_rejet = donnees.commentaire_rejet
    db.commit()
    db.refresh(observation)
    return observation
