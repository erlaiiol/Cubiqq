"""Comptes `EMPLOYE` provisionnés à la volée par un responsable logistique (voir
[phase 26](../../docs/phase/phase-26-comptes-equipe-multi-tenant.md), qui remplace la
[phase 14](../../docs/phase/phase-14-comptes-employe-a-la-volee.md) restée non codée) —
lecture seule côté employé, rattachement à l'entreprise du manager authentifié toujours
dérivé côté serveur (`api/tenant.py`), jamais accepté depuis le client.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import RoleUtilisateur, Utilisateur
from api.schemas import (
    CompteProvisionneCreeLecture,
    CompteProvisionneEcriture,
    CompteProvisionneLecture,
    SecretsCompteProvisionneLecture,
)
from api.security import (
    exiger_role,
    generer_identifiant_synthetique,
    generer_jeton_connexion,
    generer_mot_de_passe_aleatoire,
    hacher_mot_de_passe,
    obtenir_utilisateur_courant,
)
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/comptes-provisionnes", tags=["comptes-provisionnes"])

_reserve_responsable = Depends(exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE))

# Schéma d'URL interceptable par l'app Flutter (voir la phase 26) — pas de lien universel
# iOS/app link Android tant qu'aucun domaine réel n'héberge ce projet (pas de client en
# production à ce jour, voir docs/phase/phase-26-comptes-equipe-multi-tenant.md).
_SCHEMA_LIEN_CONNEXION = "cubiqq://lien"


def _statut(utilisateur: Utilisateur) -> str:
    if utilisateur.revoque_le is not None:
        return "revoque"
    if utilisateur.expire_le is not None and utilisateur.expire_le <= datetime.now(UTC):
        return "expire"
    return "actif"


def _vers_lecture(utilisateur: Utilisateur) -> CompteProvisionneLecture:
    return CompteProvisionneLecture(
        id=utilisateur.id,
        libelle=utilisateur.libelle,
        statut=_statut(utilisateur),
        expire_le=utilisateur.expire_le,
        revoque_le=utilisateur.revoque_le,
        cree_le=utilisateur.cree_le,
    )


def _get_ou_404(db: Session, entreprise_id: uuid.UUID, compte_id: uuid.UUID) -> Utilisateur:
    compte = db.scalar(
        select(Utilisateur).where(
            Utilisateur.id == compte_id,
            Utilisateur.entreprise_id == entreprise_id,
            Utilisateur.jeton_connexion_hache.is_not(None),
        )
    )
    if compte is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compte introuvable.")
    return compte


@router.post(
    "",
    response_model=CompteProvisionneCreeLecture,
    status_code=status.HTTP_201_CREATED,
    dependencies=[_reserve_responsable],
)
def creer_compte_provisionne(
    donnees: CompteProvisionneEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> CompteProvisionneCreeLecture:
    identifiant = generer_identifiant_synthetique()
    mot_de_passe = generer_mot_de_passe_aleatoire()
    jeton = generer_jeton_connexion()

    compte = Utilisateur(
        email=identifiant,
        mot_de_passe_hache=hacher_mot_de_passe(mot_de_passe),
        role=RoleUtilisateur.EMPLOYE,
        entreprise_id=entreprise_id,
        libelle=donnees.libelle,
        provisionne_par_id=utilisateur.id,
        jeton_connexion_hache=hacher_mot_de_passe(jeton),
        expire_le=datetime.now(UTC) + timedelta(days=donnees.duree_expiration_jours),
    )
    db.add(compte)
    db.commit()
    db.refresh(compte)

    return CompteProvisionneCreeLecture(
        compte=_vers_lecture(compte),
        secrets=SecretsCompteProvisionneLecture(
            identifiant=identifiant,
            mot_de_passe=mot_de_passe,
            lien_connexion=f"{_SCHEMA_LIEN_CONNEXION}/{jeton}",
        ),
    )


@router.get(
    "",
    response_model=list[CompteProvisionneLecture],
    dependencies=[_reserve_responsable],
)
def lister_comptes_provisionnes(
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[CompteProvisionneLecture]:
    comptes = db.scalars(
        select(Utilisateur)
        .where(
            Utilisateur.entreprise_id == entreprise_id,
            Utilisateur.jeton_connexion_hache.is_not(None),
        )
        .order_by(Utilisateur.cree_le)
    ).all()
    return [_vers_lecture(compte) for compte in comptes]


@router.post(
    "/{compte_id}/revoquer",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[_reserve_responsable],
)
def revoquer_compte_provisionne(
    compte_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> None:
    compte = _get_ou_404(db, entreprise_id, compte_id)
    compte.revoque_le = datetime.now(UTC)
    db.commit()


@router.post(
    "/{compte_id}/reactiver",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[_reserve_responsable],
)
def reactiver_compte_provisionne(
    compte_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> None:
    compte = _get_ou_404(db, entreprise_id, compte_id)
    compte.revoque_le = None
    db.commit()
