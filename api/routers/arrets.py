"""Endpoints CRUD pour les arrêts (voir
[phase 6](../docs/phase/phase-6-missions-trajets.md)) — un lieu/étape d'un trajet, avec un
rang de passage. Un même arrêt peut porter plusieurs tâches (ex. dépôt et récupération au
même endroit).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.corbeille import DELAI_RESTAURATION
from api.database import get_db
from api.fiches_pdf import generer_fiche_client
from api.models import Arret, RoleUtilisateur
from api.routers.lieux import get_lieu_ou_404
from api.routers.trajets import get_trajet_actif_ou_404
from api.schemas import ArretEcriture, ArretLecture
from api.security import exiger_role
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/arrets", tags=["arrets"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def _get_ou_404(db: Session, entreprise_id: uuid.UUID, arret_id: uuid.UUID) -> Arret:
    arret = db.scalar(
        select(Arret).where(Arret.id == arret_id, Arret.entreprise_id == entreprise_id)
    )
    if arret is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Arrêt introuvable.")
    return arret


def get_arret_actif_ou_404(db: Session, entreprise_id: uuid.UUID, arret_id: uuid.UUID) -> Arret:
    """Réutilisé par `api/routers/taches.py`."""
    arret = _get_ou_404(db, entreprise_id, arret_id)
    if arret.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Cet arrêt est dans la corbeille."
        )
    return arret


@router.post("", response_model=ArretLecture, status_code=status.HTTP_201_CREATED)
def creer_arret(
    donnees: ArretEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Arret:
    get_trajet_actif_ou_404(db, entreprise_id, donnees.trajet_id)
    if donnees.lieu_id is not None:
        get_lieu_ou_404(db, entreprise_id, donnees.lieu_id)
    arret = Arret(**donnees.model_dump(), entreprise_id=entreprise_id)
    db.add(arret)
    db.commit()
    db.refresh(arret)
    return arret


@router.get("", response_model=list[ArretLecture])
def lister_arrets(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[Arret]:
    condition = Arret.supprime_le.is_not(None) if corbeille else Arret.supprime_le.is_(None)
    return list(
        db.scalars(
            select(Arret)
            .where(Arret.entreprise_id == entreprise_id, condition)
            .order_by(Arret.rang)
        )
    )


@router.get("/{arret_id}", response_model=ArretLecture)
def lire_arret(
    arret_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> Arret:
    return _get_ou_404(db, entreprise_id, arret_id)


@router.put("/{arret_id}", response_model=ArretLecture)
def modifier_arret(
    arret_id: uuid.UUID,
    donnees: ArretEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Arret:
    get_trajet_actif_ou_404(db, entreprise_id, donnees.trajet_id)
    if donnees.lieu_id is not None:
        get_lieu_ou_404(db, entreprise_id, donnees.lieu_id)
    arret = _get_ou_404(db, entreprise_id, arret_id)
    for champ, valeur in donnees.model_dump().items():
        setattr(arret, champ, valeur)
    db.commit()
    db.refresh(arret)
    return arret


@router.delete("/{arret_id}", response_model=ArretLecture)
def mettre_a_la_corbeille(
    arret_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Arret:
    arret = get_arret_actif_ou_404(db, entreprise_id, arret_id)
    arret.supprime_le = datetime.now(UTC)
    db.commit()
    db.refresh(arret)
    return arret


@router.get("/{arret_id}/fiche-client.pdf")
def fiche_client(
    arret_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> Response:
    """Voir [phase 19](../docs/phase/phase-19-fiches-pdf-logistiques.md) — document imprimable
    indépendant de la fiche trajet (`api/routers/trajets.py::fiche_trajet`), jamais fusionné."""
    arret = get_arret_actif_ou_404(db, entreprise_id, arret_id)
    pdf = generer_fiche_client(db, arret)
    return Response(content=pdf, media_type="application/pdf")


@router.post("/{arret_id}/restaurer", response_model=ArretLecture)
def restaurer_arret(
    arret_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Arret:
    arret = _get_ou_404(db, entreprise_id, arret_id)
    if arret.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - arret.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    arret.supprime_le = None
    db.commit()
    db.refresh(arret)
    return arret
