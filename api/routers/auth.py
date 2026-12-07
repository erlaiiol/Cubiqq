"""Endpoints d'authentification. Volontairement **pas** d'inscription libre-service (voir
[phase 12](../../docs/phase/phase-12-securite-fiabilite.md)) : un compte responsable
logistique donne un accès complet en écriture sur son entreprise, une inscription publique
aurait permis à n'importe qui de se l'auto-attribuer. Depuis la
[phase 24](../../docs/phase/phase-24-multi-tenant-fondations.md), seul le tout premier compte
`ADMIN` se crée via `scripts/creer_utilisateur.py` (bootstrap, exécuté par une personne ayant
déjà accès à la base) — un compte `RESPONSABLE_LOGISTIQUE`/`EMPLOYE` se crée désormais via
l'API admin ([phase 25](../../docs/phase/phase-25-api-admin-entreprises.md)).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import EntrepriseORM, Utilisateur
from api.schemas import Jeton, PreferencesEcriture, UtilisateurLecture
from api.security import (
    compte_actif,
    creer_jeton_acces,
    obtenir_utilisateur_courant,
    verifier_mot_de_passe,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _entreprise_active_ou_leve(
    db: Session, utilisateur: Utilisateur, erreur: HTTPException
) -> None:
    if utilisateur.entreprise_id is None:
        return
    entreprise = db.get(EntrepriseORM, utilisateur.entreprise_id)
    if entreprise is None or not entreprise.actif:
        raise erreur


@router.post("/connexion", response_model=Jeton)
def connecter(
    identifiants: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
) -> Jeton:
    erreur = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Email ou mot de passe incorrect."
    )
    utilisateur = db.scalar(select(Utilisateur).where(Utilisateur.email == identifiants.username))
    if utilisateur is None or not verifier_mot_de_passe(
        identifiants.password, utilisateur.mot_de_passe_hache
    ):
        raise erreur
    if not compte_actif(utilisateur):
        raise erreur

    _entreprise_active_ou_leve(db, utilisateur, erreur)

    return Jeton(access_token=creer_jeton_acces(utilisateur.id, utilisateur.entreprise_id))


@router.post("/lien/{jeton}", response_model=Jeton)
def connecter_par_lien(jeton: str, db: Session = Depends(get_db)) -> Jeton:
    """Connexion par lien de connexion réutilisable d'un compte `EMPLOYE` provisionné (voir
    [phase 26](../../docs/phase/phase-26-comptes-equipe-multi-tenant.md)) — public,
    l'authentification est portée entièrement par l'entropie du jeton, pas par un mot de
    passe saisi.

    `jeton_connexion_hache` est haché avec `hacher_mot_de_passe` (bcrypt, salé) comme un mot
    de passe classique, donc non indexable par égalité directe — on ne s'attend qu'à une
    poignée de comptes provisionnés par entreprise (contexte PME), le balayage des candidats
    reste négligeable en pratique.
    """
    erreur = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Lien de connexion invalide."
    )
    candidats = db.scalars(
        select(Utilisateur).where(Utilisateur.jeton_connexion_hache.is_not(None))
    )
    utilisateur = None
    for candidat in candidats:
        if candidat.jeton_connexion_hache is not None and verifier_mot_de_passe(
            jeton, candidat.jeton_connexion_hache
        ):
            utilisateur = candidat
            break
    if utilisateur is None or not compte_actif(utilisateur):
        raise erreur

    _entreprise_active_ou_leve(db, utilisateur, erreur)

    return Jeton(access_token=creer_jeton_acces(utilisateur.id, utilisateur.entreprise_id))


@router.get("/moi", response_model=UtilisateurLecture)
def lire_profil(
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> Utilisateur:
    return utilisateur


@router.put("/moi/preferences", response_model=UtilisateurLecture)
def modifier_preferences(
    donnees: PreferencesEcriture,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> Utilisateur:
    """Personnalise la marge de sécurité de l'utilisateur (voir
    [phase 1](../docs/phase/phase-1-modele-donnees.md)) — appliquée par défaut à ses futurs
    calculs tant qu'il ne la surcharge pas explicitement (voir `CalculDemande`).
    """
    utilisateur.marge_cm = donnees.marge_cm
    utilisateur.marge_volume_ratio = donnees.marge_volume_ratio
    db.commit()
    db.refresh(utilisateur)
    return utilisateur
