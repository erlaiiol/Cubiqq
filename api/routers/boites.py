from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.corbeille import DELAI_RESTAURATION
from api.database import get_db
from api.models import BoiteORM, BoiteProduitORM, RoleUtilisateur
from api.routers.produits import get_produit_ou_404
from api.schemas import BoiteEcriture, BoiteLecture
from api.security import exiger_role
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/boites", tags=["boites"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def _get_ou_404(db: Session, entreprise_id: uuid.UUID, boite_id: uuid.UUID) -> BoiteORM:
    boite = db.scalar(
        select(BoiteORM).where(BoiteORM.id == boite_id, BoiteORM.entreprise_id == entreprise_id)
    )
    if boite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Boîte introuvable.")
    return boite


def _remplacer_capacites(
    db: Session, entreprise_id: uuid.UUID, boite: BoiteORM, donnees: BoiteEcriture
) -> None:
    """Remplace intégralement les capacités de la boîte par celles du payload — pas de diff fin,
    cohérent avec la simplicité déjà choisie ailleurs dans ce projet pour des sous-listes
    éditées en bloc (voir `Tache.blocs`, remplacée en entier à chaque modification).

    Valide que chaque `produit_id` appartient à l'entreprise courante (voir
    [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md)) — sans quoi une boîte
    pourrait référencer un produit d'une autre entreprise, une fuite d'isolation par ailleurs
    non couverte par la contrainte `FOREIGN KEY` seule (qui ne connaît pas le tenant).
    """
    boite.capacites.clear()
    for capacite in donnees.capacites:
        get_produit_ou_404(db, entreprise_id, capacite.produit_id)
        boite.capacites.append(
            BoiteProduitORM(produit_id=capacite.produit_id, quantite_max=capacite.quantite_max)
        )


@router.post("", response_model=BoiteLecture, status_code=status.HTTP_201_CREATED)
def creer_boite(
    donnees: BoiteEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> BoiteORM:
    boite = BoiteORM(**donnees.model_dump(exclude={"capacites"}), entreprise_id=entreprise_id)
    _remplacer_capacites(db, entreprise_id, boite, donnees)
    db.add(boite)
    db.commit()
    db.refresh(boite)
    return boite


@router.get("", response_model=list[BoiteLecture])
def lister_boites(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[BoiteORM]:
    condition = BoiteORM.supprime_le.is_not(None) if corbeille else BoiteORM.supprime_le.is_(None)
    return list(
        db.scalars(
            select(BoiteORM)
            .where(BoiteORM.entreprise_id == entreprise_id, condition)
            .order_by(BoiteORM.nom)
        )
    )


@router.get("/{boite_id}", response_model=BoiteLecture)
def lire_boite(
    boite_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> BoiteORM:
    return _get_ou_404(db, entreprise_id, boite_id)


@router.put("/{boite_id}", response_model=BoiteLecture)
def modifier_boite(
    boite_id: uuid.UUID,
    donnees: BoiteEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> BoiteORM:
    boite = _get_ou_404(db, entreprise_id, boite_id)
    for champ, valeur in donnees.model_dump(exclude={"capacites"}).items():
        setattr(boite, champ, valeur)
    _remplacer_capacites(db, entreprise_id, boite, donnees)
    db.commit()
    db.refresh(boite)
    return boite


@router.delete("/{boite_id}", response_model=BoiteLecture)
def mettre_a_la_corbeille(
    boite_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> BoiteORM:
    boite = _get_ou_404(db, entreprise_id, boite_id)
    if boite.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Cette boîte est dans la corbeille."
        )
    boite.supprime_le = datetime.now(UTC)
    db.commit()
    db.refresh(boite)
    return boite


@router.post("/{boite_id}/restaurer", response_model=BoiteLecture)
def restaurer_boite(
    boite_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> BoiteORM:
    boite = _get_ou_404(db, entreprise_id, boite_id)
    if boite.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - boite.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    boite.supprime_le = None
    db.commit()
    db.refresh(boite)
    return boite
