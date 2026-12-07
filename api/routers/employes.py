"""Endpoints CRUD pour les employés (voir
[phase 6](../docs/phase/phase-6-missions-trajets.md)) — des personnes affectées à une mission,
distinctes des comptes `Utilisateur` de l'app. Aucune contrainte géométrique/physique ici :
pas de dataclass domaine, la validation Pydantic suffit.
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
    Employe,
    HabiliteEmploye,
    IndisponibiliteEmploye,
    RoleUtilisateur,
    Utilisateur,
)
from api.schemas import (
    EmployeEcriture,
    EmployeLecture,
    HabiliteEmployeEcriture,
    HabiliteEmployeLecture,
    IndisponibiliteEmployeEcriture,
    IndisponibiliteEmployeLecture,
)
from api.security import exiger_role, obtenir_utilisateur_courant
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/employes", tags=["employes"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def _get_ou_404(db: Session, entreprise_id: uuid.UUID, employe_id: uuid.UUID) -> Employe:
    employe = db.scalar(
        select(Employe).where(Employe.id == employe_id, Employe.entreprise_id == entreprise_id)
    )
    if employe is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employé introuvable.")
    return employe


def get_employes_actifs_ou_404(
    db: Session, entreprise_id: uuid.UUID, employe_ids: list[uuid.UUID]
) -> list[Employe]:
    """Réutilisé par `api/routers/missions.py` pour valider `employe_ids` en un lot."""
    lignes = list(
        db.scalars(
            select(Employe).where(
                Employe.id.in_(employe_ids), Employe.entreprise_id == entreprise_id
            )
        )
    )
    trouves = {ligne.id for ligne in lignes}
    manquants = [str(i) for i in employe_ids if i not in trouves]
    if manquants:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employé(s) introuvable(s) : {', '.join(manquants)}.",
        )
    a_la_corbeille = [str(ligne.id) for ligne in lignes if ligne.supprime_le is not None]
    if a_la_corbeille:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Employé(s) à la corbeille : {', '.join(a_la_corbeille)}.",
        )
    return lignes


@router.post("", response_model=EmployeLecture, status_code=status.HTTP_201_CREATED)
def creer_employe(
    donnees: EmployeEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Employe:
    employe = Employe(**donnees.model_dump(), entreprise_id=entreprise_id)
    db.add(employe)
    db.commit()
    db.refresh(employe)
    return employe


def _masquer_taux_horaire_si_employe(
    lecture: EmployeLecture, utilisateur: Utilisateur
) -> EmployeLecture:
    """Voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — donnée sensible,
    proche d'une donnée de paie : invisible au rôle `employe`, garde-fou serveur explicite
    (pas seulement une omission côté UI)."""
    if utilisateur.role != RoleUtilisateur.EMPLOYE:
        return lecture
    return lecture.model_copy(update={"taux_horaire_eur": None})


@router.get("", response_model=list[EmployeLecture])
def lister_employes(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> list[EmployeLecture]:
    condition = Employe.supprime_le.is_not(None) if corbeille else Employe.supprime_le.is_(None)
    employes = db.scalars(
        select(Employe)
        .where(Employe.entreprise_id == entreprise_id, condition)
        .order_by(Employe.nom)
    )
    return [
        _masquer_taux_horaire_si_employe(EmployeLecture.model_validate(e), utilisateur)
        for e in employes
    ]


@router.get("/{employe_id}", response_model=EmployeLecture)
def lire_employe(
    employe_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> EmployeLecture:
    employe = _get_ou_404(db, entreprise_id, employe_id)
    return _masquer_taux_horaire_si_employe(EmployeLecture.model_validate(employe), utilisateur)


@router.put("/{employe_id}", response_model=EmployeLecture)
def modifier_employe(
    employe_id: uuid.UUID,
    donnees: EmployeEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Employe:
    employe = _get_ou_404(db, entreprise_id, employe_id)
    for champ, valeur in donnees.model_dump().items():
        setattr(employe, champ, valeur)
    db.commit()
    db.refresh(employe)
    return employe


@router.delete("/{employe_id}", response_model=EmployeLecture)
def mettre_a_la_corbeille(
    employe_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Employe:
    employe = _get_ou_404(db, entreprise_id, employe_id)
    if employe.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Cet employé est déjà à la corbeille."
        )
    employe.supprime_le = datetime.now(UTC)
    db.commit()
    db.refresh(employe)
    return employe


@router.post("/{employe_id}/restaurer", response_model=EmployeLecture)
def restaurer_employe(
    employe_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Employe:
    employe = _get_ou_404(db, entreprise_id, employe_id)
    if employe.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - employe.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    employe.supprime_le = None
    db.commit()
    db.refresh(employe)
    return employe


def _get_habilitation_ou_404(
    db: Session, entreprise_id: uuid.UUID, employe_id: uuid.UUID, habilitation_id: uuid.UUID
) -> HabiliteEmploye:
    habilitation = db.scalar(
        select(HabiliteEmploye).where(
            HabiliteEmploye.id == habilitation_id,
            HabiliteEmploye.employe_id == employe_id,
            HabiliteEmploye.entreprise_id == entreprise_id,
        )
    )
    if habilitation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Habilitation introuvable."
        )
    return habilitation


@router.post(
    "/{employe_id}/habilitations",
    response_model=HabiliteEmployeLecture,
    status_code=status.HTTP_201_CREATED,
)
def creer_habilitation(
    employe_id: uuid.UUID,
    donnees: HabiliteEmployeEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> HabiliteEmploye:
    _get_ou_404(db, entreprise_id, employe_id)
    habilitation = HabiliteEmploye(
        **donnees.model_dump(), employe_id=employe_id, entreprise_id=entreprise_id
    )
    db.add(habilitation)
    db.commit()
    db.refresh(habilitation)
    return habilitation


@router.get("/{employe_id}/habilitations", response_model=list[HabiliteEmployeLecture])
def lister_habilitations(
    employe_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[HabiliteEmploye]:
    _get_ou_404(db, entreprise_id, employe_id)
    return list(
        db.scalars(
            select(HabiliteEmploye).where(
                HabiliteEmploye.employe_id == employe_id,
                HabiliteEmploye.entreprise_id == entreprise_id,
            )
        )
    )


@router.delete(
    "/{employe_id}/habilitations/{habilitation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def supprimer_habilitation(
    employe_id: uuid.UUID,
    habilitation_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> None:
    habilitation = _get_habilitation_ou_404(db, entreprise_id, employe_id, habilitation_id)
    db.delete(habilitation)
    db.commit()


def _get_indisponibilite_ou_404(
    db: Session, entreprise_id: uuid.UUID, employe_id: uuid.UUID, indisponibilite_id: uuid.UUID
) -> IndisponibiliteEmploye:
    indisponibilite = db.scalar(
        select(IndisponibiliteEmploye).where(
            IndisponibiliteEmploye.id == indisponibilite_id,
            IndisponibiliteEmploye.employe_id == employe_id,
            IndisponibiliteEmploye.entreprise_id == entreprise_id,
        )
    )
    if indisponibilite is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Indisponibilité introuvable."
        )
    return indisponibilite


@router.post(
    "/{employe_id}/indisponibilites",
    response_model=IndisponibiliteEmployeLecture,
    status_code=status.HTTP_201_CREATED,
)
def creer_indisponibilite(
    employe_id: uuid.UUID,
    donnees: IndisponibiliteEmployeEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> IndisponibiliteEmploye:
    _get_ou_404(db, entreprise_id, employe_id)
    indisponibilite = IndisponibiliteEmploye(
        **donnees.model_dump(), employe_id=employe_id, entreprise_id=entreprise_id
    )
    db.add(indisponibilite)
    db.commit()
    db.refresh(indisponibilite)
    return indisponibilite


@router.get("/{employe_id}/indisponibilites", response_model=list[IndisponibiliteEmployeLecture])
def lister_indisponibilites(
    employe_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[IndisponibiliteEmploye]:
    _get_ou_404(db, entreprise_id, employe_id)
    return list(
        db.scalars(
            select(IndisponibiliteEmploye).where(
                IndisponibiliteEmploye.employe_id == employe_id,
                IndisponibiliteEmploye.entreprise_id == entreprise_id,
            )
        )
    )


@router.delete(
    "/{employe_id}/indisponibilites/{indisponibilite_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def supprimer_indisponibilite(
    employe_id: uuid.UUID,
    indisponibilite_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> None:
    indisponibilite = _get_indisponibilite_ou_404(
        db, entreprise_id, employe_id, indisponibilite_id
    )
    db.delete(indisponibilite)
    db.commit()
