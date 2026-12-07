from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.corbeille import DELAI_RESTAURATION
from api.database import get_db
from api.models import ProduitORM, RoleUtilisateur
from api.schemas import ProduitEcriture, ProduitLecture
from api.security import exiger_role
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/produits", tags=["produits"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def get_produit_ou_404(
    db: Session, entreprise_id: uuid.UUID, produit_id: uuid.UUID
) -> ProduitORM:
    """Réutilisé par `api/routers/boites.py` pour valider les capacités déclarées."""
    produit = db.scalar(
        select(ProduitORM).where(
            ProduitORM.id == produit_id, ProduitORM.entreprise_id == entreprise_id
        )
    )
    if produit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Produit introuvable.")
    return produit


@router.post("", response_model=ProduitLecture, status_code=status.HTTP_201_CREATED)
def creer_produit(
    donnees: ProduitEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> ProduitORM:
    produit = ProduitORM(**donnees.model_dump(), entreprise_id=entreprise_id)
    db.add(produit)
    db.commit()
    db.refresh(produit)
    return produit


@router.get("", response_model=list[ProduitLecture])
def lister_produits(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[ProduitORM]:
    condition = (
        ProduitORM.supprime_le.is_not(None) if corbeille else ProduitORM.supprime_le.is_(None)
    )
    return list(
        db.scalars(
            select(ProduitORM)
            .where(ProduitORM.entreprise_id == entreprise_id, condition)
            .order_by(ProduitORM.nom)
        )
    )


@router.get("/{produit_id}", response_model=ProduitLecture)
def lire_produit(
    produit_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> ProduitORM:
    return get_produit_ou_404(db, entreprise_id, produit_id)


@router.put("/{produit_id}", response_model=ProduitLecture)
def modifier_produit(
    produit_id: uuid.UUID,
    donnees: ProduitEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> ProduitORM:
    produit = get_produit_ou_404(db, entreprise_id, produit_id)
    for champ, valeur in donnees.model_dump().items():
        setattr(produit, champ, valeur)
    db.commit()
    db.refresh(produit)
    return produit


@router.delete("/{produit_id}", response_model=ProduitLecture)
def mettre_a_la_corbeille(
    produit_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> ProduitORM:
    produit = get_produit_ou_404(db, entreprise_id, produit_id)
    if produit.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Ce produit est dans la corbeille."
        )
    produit.supprime_le = datetime.now(UTC)
    db.commit()
    db.refresh(produit)
    return produit


@router.post("/{produit_id}/restaurer", response_model=ProduitLecture)
def restaurer_produit(
    produit_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> ProduitORM:
    produit = get_produit_ou_404(db, entreprise_id, produit_id)
    if produit.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - produit.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    produit.supprime_le = None
    db.commit()
    db.refresh(produit)
    return produit
