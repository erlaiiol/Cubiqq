"""Gestion des entreprises clientes par l'admin de la plateforme (voir
[phase 25](../../docs/phase/phase-25-api-admin-entreprises.md)) — seul moyen de créer une
entreprise et son premier compte `RESPONSABLE_LOGISTIQUE`, pour ne jamais permettre la
création d'un compte à privilèges étendus par un autre chemin (principe de moindre
privilège, voir [phase 12](../../docs/phase/phase-12-securite-fiabilite.md)).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import EntrepriseORM, RoleUtilisateur, Utilisateur
from api.schemas import (
    EntrepriseCreation,
    EntrepriseCreeeLecture,
    EntrepriseLecture,
    PremierCompteLecture,
)
from api.security import (
    exiger_role,
    generer_identifiant_synthetique,
    generer_mot_de_passe_aleatoire,
    hacher_mot_de_passe,
)

router = APIRouter(prefix="/admin", tags=["admin"])

_reserve_admin = Depends(exiger_role(RoleUtilisateur.ADMIN))


def _obtenir_entreprise_ou_404(db: Session, entreprise_id: uuid.UUID) -> EntrepriseORM:
    entreprise = db.get(EntrepriseORM, entreprise_id)
    if entreprise is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entreprise introuvable.")
    return entreprise


def _vers_lecture(db: Session, entreprise: EntrepriseORM) -> EntrepriseLecture:
    nombre_comptes = db.scalar(
        select(func.count())
        .select_from(Utilisateur)
        .where(Utilisateur.entreprise_id == entreprise.id)
    )
    return EntrepriseLecture(
        id=entreprise.id,
        nom=entreprise.nom,
        actif=entreprise.actif,
        cree_le=entreprise.cree_le,
        nombre_comptes=nombre_comptes or 0,
    )


@router.post(
    "/entreprises",
    response_model=EntrepriseCreeeLecture,
    status_code=status.HTTP_201_CREATED,
    dependencies=[_reserve_admin],
)
def creer_entreprise(
    donnees: EntrepriseCreation, db: Session = Depends(get_db)
) -> EntrepriseCreeeLecture:
    entreprise = EntrepriseORM(nom=donnees.nom)
    db.add(entreprise)
    db.flush()

    identifiant = generer_identifiant_synthetique()
    mot_de_passe = generer_mot_de_passe_aleatoire()
    manager = Utilisateur(
        email=identifiant,
        mot_de_passe_hache=hacher_mot_de_passe(mot_de_passe),
        role=RoleUtilisateur.RESPONSABLE_LOGISTIQUE,
        entreprise_id=entreprise.id,
    )
    db.add(manager)
    db.commit()

    return EntrepriseCreeeLecture(
        entreprise=_vers_lecture(db, entreprise),
        premier_compte=PremierCompteLecture(identifiant=identifiant, mot_de_passe=mot_de_passe),
    )


@router.get("/entreprises", response_model=list[EntrepriseLecture], dependencies=[_reserve_admin])
def lister_entreprises(db: Session = Depends(get_db)) -> list[EntrepriseLecture]:
    entreprises = db.scalars(select(EntrepriseORM).order_by(EntrepriseORM.cree_le)).all()
    return [_vers_lecture(db, entreprise) for entreprise in entreprises]


@router.post(
    "/entreprises/{entreprise_id}/desactiver",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[_reserve_admin],
)
def desactiver_entreprise(entreprise_id: uuid.UUID, db: Session = Depends(get_db)) -> None:
    entreprise = _obtenir_entreprise_ou_404(db, entreprise_id)
    entreprise.actif = False
    db.commit()


@router.post(
    "/entreprises/{entreprise_id}/reactiver",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[_reserve_admin],
)
def reactiver_entreprise(entreprise_id: uuid.UUID, db: Session = Depends(get_db)) -> None:
    entreprise = _obtenir_entreprise_ou_404(db, entreprise_id)
    entreprise.actif = True
    db.commit()
