"""Authentification (JWT) et autorisation (rôles) — voir development-rules.md :
authentification/autorisation vérifiées à chaque endpoint exposant une donnée ou une action.
"""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from api.config import settings
from api.database import get_db
from api.models import EntrepriseORM, RoleUtilisateur, Utilisateur

_contexte_mot_de_passe = CryptContext(schemes=["bcrypt"], deprecated="auto")
_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/connexion")


def hacher_mot_de_passe(mot_de_passe: str) -> str:
    return str(_contexte_mot_de_passe.hash(mot_de_passe))


def verifier_mot_de_passe(mot_de_passe: str, hache: str) -> bool:
    return bool(_contexte_mot_de_passe.verify(mot_de_passe, hache))


def generer_identifiant_synthetique() -> str:
    """Email synthétique pour un compte n'ayant pas besoin d'une adresse réelle (voir
    [phase 25](../docs/phase/phase-25-api-admin-entreprises.md)) — jamais utilisé pour
    envoyer un message, uniquement comme identifiant de connexion. `secrets.token_hex`
    (pas `uuid4`) pour rester cohérent avec `generer_mot_de_passe_aleatoire` ci-dessous,
    toutes deux des chaînes aléatoires cryptographiquement sûres de la stdlib.
    """
    return f"{secrets.token_hex(8)}@comptes.cubiqq.fr"


def generer_mot_de_passe_aleatoire() -> str:
    return secrets.token_urlsafe(16)


def generer_jeton_connexion() -> str:
    """Jeton haute entropie pour le lien de connexion réutilisable d'un compte provisionné
    (voir [phase 26](../docs/phase/phase-26-comptes-equipe-multi-tenant.md)) — stocké
    haché (`jeton_connexion_hache`, via `hacher_mot_de_passe`), jamais en clair, même
    rigueur qu'un mot de passe.
    """
    return secrets.token_urlsafe(32)


def compte_actif(utilisateur: Utilisateur) -> bool:
    """`True` si rien ne bloque la connexion de ce compte à l'instant présent — un compte
    non provisionné (`revoque_le`/`expire_le` tous deux `None`) est toujours actif.
    Réutilisé par `/auth/connexion` **et** `/auth/lien/{jeton}` (voir
    [phase 26](../docs/phase/phase-26-comptes-equipe-multi-tenant.md)) pour que le
    garde-fou révoqué/expiré ne soit jamais dupliqué ni oublié sur l'une des deux voies.
    """
    if utilisateur.revoque_le is not None:
        return False
    if utilisateur.expire_le is not None and utilisateur.expire_le <= datetime.now(UTC):
        return False
    return True


def creer_jeton_acces(utilisateur_id: uuid.UUID, entreprise_id: uuid.UUID | None) -> str:
    """`entreprise_id` (voir
    [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md)) est `None` pour un compte
    `ADMIN` — embarqué à titre d'information/d'audit, jamais relu comme source de vérité pour
    le scoping (`api/tenant.py` relit toujours `Utilisateur.entreprise_id` en base à chaque
    requête, cohérent avec "ne jamais faire confiance au client").
    """
    expiration = datetime.now(UTC) + timedelta(minutes=settings.jwt_expiration_minutes)
    payload = {
        "sub": str(utilisateur_id),
        "entreprise_id": str(entreprise_id) if entreprise_id is not None else None,
        "exp": expiration,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def obtenir_utilisateur_courant(
    jeton: str = Depends(_oauth2_scheme), db: Session = Depends(get_db)
) -> Utilisateur:
    erreur_identification = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Identifiants invalides.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(jeton, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        utilisateur_id = uuid.UUID(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError) as exc:
        raise erreur_identification from exc

    utilisateur = db.get(Utilisateur, utilisateur_id)
    if utilisateur is None:
        raise erreur_identification
    # Revalidé à chaque requête, pas seulement à la connexion (voir
    # docs/phase/phase-38-durcissement-multi-tenant-doc.md) — un jeton déjà émis reste sinon
    # pleinement valide jusqu'à son expiration naturelle (`jwt_expiration_minutes`, 12h par
    # défaut) même après une révocation de compte ou une désactivation d'entreprise, ce qui
    # contredit "révocable à tout moment" (voir parametres_screen.dart côté Flutter). Trouvé en
    # vérifiant que `test_desactiver_une_entreprise_coupe_l_acces_de_tous_ses_comptes` ne
    # couvrait en réalité qu'une nouvelle connexion, jamais un jeton déjà émis.
    if not compte_actif(utilisateur):
        raise erreur_identification
    if utilisateur.entreprise_id is not None:
        entreprise = db.get(EntrepriseORM, utilisateur.entreprise_id)
        if entreprise is None or not entreprise.actif:
            raise erreur_identification
    return utilisateur


def exiger_role(*roles_autorises: RoleUtilisateur) -> Callable[[Utilisateur], Utilisateur]:
    """Dépendance FastAPI : restreint un endpoint à un ou plusieurs rôles (voir
    docs/product.md — le responsable logistique édite, l'employé de quai consulte).
    """

    def verification(
        utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
    ) -> Utilisateur:
        if utilisateur.role not in roles_autorises:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Action réservée à un rôle non détenu par cet utilisateur.",
            )
        return utilisateur

    return verification
