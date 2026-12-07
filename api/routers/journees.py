"""Endpoints CRUD pour les journées (voir
[phase 6](../docs/phase/phase-6-missions-trajets.md)) — le temps alloué à la validation des
tâches des missions. Aucune contrainte géométrique/physique ici : pas de dataclass domaine,
la validation Pydantic (`JourneeEcriture`) et la contrainte `UNIQUE(entreprise_id, date)` en
base suffisent.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.corbeille import DELAI_RESTAURATION, marquer_cascade_journee
from api.database import get_db
from api.models import Journee, RoleUtilisateur
from api.schemas import JourneeEcriture, JourneeLecture
from api.security import exiger_role
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/journees", tags=["journees"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def _get_ou_404(db: Session, entreprise_id: uuid.UUID, journee_id: uuid.UUID) -> Journee:
    journee = db.scalar(
        select(Journee).where(Journee.id == journee_id, Journee.entreprise_id == entreprise_id)
    )
    if journee is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Journée introuvable.")
    return journee


def get_journee_active_ou_404(
    db: Session, entreprise_id: uuid.UUID, journee_id: uuid.UUID
) -> Journee:
    """Réutilisé par `api/routers/missions.py` pour valider `journee_id`."""
    journee = _get_ou_404(db, entreprise_id, journee_id)
    if journee.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Cette journée est dans la corbeille."
        )
    return journee


@router.post("", response_model=JourneeLecture, status_code=status.HTTP_201_CREATED)
def creer_journee(
    donnees: JourneeEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Journee:
    journee = Journee(**donnees.model_dump(), entreprise_id=entreprise_id)
    db.add(journee)
    db.commit()
    db.refresh(journee)
    return journee


@router.get("", response_model=list[JourneeLecture])
def lister_journees(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[Journee]:
    condition = Journee.supprime_le.is_not(None) if corbeille else Journee.supprime_le.is_(None)
    return list(
        db.scalars(
            select(Journee)
            .where(Journee.entreprise_id == entreprise_id, condition)
            .order_by(Journee.date)
        )
    )


@router.get("/{journee_id}", response_model=JourneeLecture)
def lire_journee(
    journee_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> Journee:
    return _get_ou_404(db, entreprise_id, journee_id)


@router.put("/{journee_id}", response_model=JourneeLecture)
def modifier_journee(
    journee_id: uuid.UUID,
    donnees: JourneeEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Journee:
    journee = _get_ou_404(db, entreprise_id, journee_id)
    for champ, valeur in donnees.model_dump().items():
        setattr(journee, champ, valeur)
    db.commit()
    db.refresh(journee)
    return journee


@router.delete("/{journee_id}", response_model=JourneeLecture)
def mettre_a_la_corbeille(
    journee_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Journee:
    journee = get_journee_active_ou_404(db, entreprise_id, journee_id)
    quand = datetime.now(UTC)
    journee.supprime_le = quand
    marquer_cascade_journee(db, journee_id, None, quand)
    db.commit()
    db.refresh(journee)
    return journee


@router.post("/{journee_id}/restaurer", response_model=JourneeLecture)
def restaurer_journee(
    journee_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Journee:
    journee = _get_ou_404(db, entreprise_id, journee_id)
    if journee.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - journee.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    ancien = journee.supprime_le
    journee.supprime_le = None
    marquer_cascade_journee(db, journee_id, ancien, None)
    db.commit()
    db.refresh(journee)
    return journee
