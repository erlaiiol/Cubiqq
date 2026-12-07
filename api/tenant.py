"""Dépendance FastAPI de scoping multi-tenant (voir
[phase 24](../docs/phase/phase-24-multi-tenant-fondations.md)) — point de passage unique
réutilisé par tous les routeurs exposant une ressource métier, pour que chaque requête ne
puisse jamais lire ni modifier une donnée n'appartenant pas à l'entreprise de l'utilisateur
authentifié.

Relit `Utilisateur.entreprise_id` en base à chaque requête (via `obtenir_utilisateur_courant`)
plutôt que de faire confiance à un éventuel claim du JWT — cohérent avec development-rules.md
("ne jamais faire confiance au client").
"""

from __future__ import annotations

import uuid

from fastapi import Depends, HTTPException, status

from api.models import Utilisateur
from api.security import obtenir_utilisateur_courant


def entreprise_id_courante(
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> uuid.UUID:
    """Un compte `ADMIN` n'a pas d'entreprise (`entreprise_id` NULL, imposé par
    `ck_utilisateur_entreprise_coherente_avec_role`) — il n'a donc par construction accès à
    aucune ressource métier tenant-scoped, seulement aux routes admin de la
    [phase 25](../docs/phase/phase-25-api-admin-entreprises.md).
    """
    if utilisateur.entreprise_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Action réservée à un compte rattaché à une entreprise.",
        )
    return utilisateur.entreprise_id
