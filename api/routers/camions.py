from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import CamionORM, RoleUtilisateur
from api.schemas import CamionEcriture, CamionLecture
from api.security import exiger_role
from api.tenant import entreprise_id_courante
from engine.models import Camion as CamionDomaine
from engine.models import Essieu as EssieuDomaine

router = APIRouter(prefix="/camions", tags=["camions"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def _valider_invariants(donnees: CamionEcriture) -> None:
    """Réutilise les invariants du domaine ([phase 1](../docs/phase/phase-1-modele-donnees.md))
    en construisant un `Camion` transitoire — ne jamais dupliquer les règles de validation.
    """
    CamionDomaine(
        id="validation",
        longueur_int_cm=donnees.longueur_int_cm,
        largeur_int_cm=donnees.largeur_int_cm,
        hauteur_int_cm=donnees.hauteur_int_cm,
        largeur_porte_cm=donnees.largeur_porte_cm,
        hauteur_porte_cm=donnees.hauteur_porte_cm,
        poids_max_kg=donnees.poids_max_kg,
        contraintes=tuple(donnees.contraintes),
        contraintes_essieux=tuple(donnees.contraintes_essieux),
        essieux=tuple(
            EssieuDomaine(position_cm=e.position_cm, charge_max_kg=e.charge_max_kg)
            for e in donnees.essieux
        ),
        volume_utile_m3=donnees.volume_utile_m3,
    )


def get_camion_ou_404(
    db: Session, entreprise_id: uuid.UUID, camion_id: uuid.UUID
) -> CamionORM:
    """Réutilisé par `api/routers/taches.py`/`api/routers/calculs.py` — filtré par
    `entreprise_id` pour qu'un camion d'une autre entreprise renvoie 404, jamais 403 (voir
    [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md), pour ne pas confirmer son
    existence).
    """
    camion = db.scalar(
        select(CamionORM).where(
            CamionORM.id == camion_id, CamionORM.entreprise_id == entreprise_id
        )
    )
    if camion is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Camion introuvable.")
    return camion


@router.post("", response_model=CamionLecture, status_code=status.HTTP_201_CREATED)
def creer_camion(
    donnees: CamionEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> CamionORM:
    _valider_invariants(donnees)
    camion = CamionORM(**donnees.model_dump(), entreprise_id=entreprise_id)
    db.add(camion)
    db.commit()
    db.refresh(camion)
    return camion


@router.get("", response_model=list[CamionLecture])
def lister_camions(
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[CamionORM]:
    return list(
        db.scalars(
            select(CamionORM)
            .where(CamionORM.entreprise_id == entreprise_id)
            .order_by(CamionORM.nom)
        )
    )


@router.get("/{camion_id}", response_model=CamionLecture)
def lire_camion(
    camion_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> CamionORM:
    return get_camion_ou_404(db, entreprise_id, camion_id)


@router.put("/{camion_id}", response_model=CamionLecture)
def modifier_camion(
    camion_id: uuid.UUID,
    donnees: CamionEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> CamionORM:
    _valider_invariants(donnees)
    camion = get_camion_ou_404(db, entreprise_id, camion_id)
    for champ, valeur in donnees.model_dump().items():
        setattr(camion, champ, valeur)
    db.commit()
    db.refresh(camion)
    return camion


@router.delete("/{camion_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_camion(
    camion_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> None:
    camion = get_camion_ou_404(db, entreprise_id, camion_id)
    db.delete(camion)
    db.commit()
