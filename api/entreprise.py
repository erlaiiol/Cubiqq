"""Accès à la ligne `EntrepriseORM` de l'entreprise courante (voir
[phase 24](../docs/phase/phase-24-multi-tenant-fondations.md)) — partagé par
`api/routers/entreprise.py` (upload/lecture/suppression du logo) et `api/fiches_pdf.py` (lecture
du logo pour l'en-tête des documents), même rôle que `api/mission_taches.py` pour éviter de
dupliquer un pattern à plusieurs endroits.

Avant cette phase, `EntrepriseORM` était une ligne singleton créée à la volée si absente (voir
`ID_PARAMETRES_ENTREPRISE`) : ce n'est plus possible ni nécessaire, chaque entreprise cliente
existe déjà en base (créée à son provisionnement, voir
[phase 25](../docs/phase/phase-25-api-admin-entreprises.md)) avant que quiconque de son équipe
ne puisse s'authentifier.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from api.models import EntrepriseORM


def obtenir_entreprise(db: Session, entreprise_id: uuid.UUID) -> EntrepriseORM:
    entreprise = db.get(EntrepriseORM, entreprise_id)
    assert entreprise is not None, "entreprise_id référencé par un compte doit toujours exister"
    return entreprise
