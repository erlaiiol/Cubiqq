"""Endpoints pour les pièces jointes génériques (photos, PDF) — voir
[phase 33](../../docs/phase/phase-33-pieces-jointes-generiques.md). Réutilisable par toute
entité listée dans `TypeEntitePieceJointe` (Observation client/lieu, Tâche, Incident — voir
[phase 34](../../docs/phase/phase-34-journal-incidents-operationnels.md)), rattachement par
`(type_entite, entite_id)` plutôt qu'un champ binaire dupliqué par entité.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import (
    IncidentOperationnelORM,
    ObservationClientORM,
    ObservationLieuORM,
    PieceJointeORM,
    RoleUtilisateur,
    Tache,
    TypeEntitePieceJointe,
    Utilisateur,
)
from api.schemas import PieceJointeLecture
from api.security import exiger_role
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/pieces-jointes", tags=["pieces-jointes"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)

_TAILLE_MAX_OCTETS = 10 * 1024 * 1024

# Type MIME déclaré par le client -> signature d'octets attendue en tête de fichier. Ne jamais se
# fier uniquement au `content_type` fourni par le client (voir development-rules.md, "validation
# des entrées côté serveur systématique"), même précédent que `api/routers/entreprise.py`.
_SIGNATURES: dict[str, bytes] = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
    "application/pdf": b"%PDF-",
}

# Pas de contrainte FK possible sur `entite_id` (colonne polymorphique, voir `PieceJointeORM`) :
# la cohérence type_entite/entite_id et l'isolation tenant sont donc vérifiées ici, jamais
# supposées respectées par le client.


def _observation_client_existe(db: Session, entreprise_id: uuid.UUID, entite_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(ObservationClientORM.id).where(
                ObservationClientORM.id == entite_id,
                ObservationClientORM.entreprise_id == entreprise_id,
            )
        )
        is not None
    )


def _observation_lieu_existe(db: Session, entreprise_id: uuid.UUID, entite_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(ObservationLieuORM.id).where(
                ObservationLieuORM.id == entite_id,
                ObservationLieuORM.entreprise_id == entreprise_id,
            )
        )
        is not None
    )


def _tache_existe(db: Session, entreprise_id: uuid.UUID, entite_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(Tache.id).where(Tache.id == entite_id, Tache.entreprise_id == entreprise_id)
        )
        is not None
    )


def _incident_existe(db: Session, entreprise_id: uuid.UUID, entite_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(IncidentOperationnelORM.id).where(
                IncidentOperationnelORM.id == entite_id,
                IncidentOperationnelORM.entreprise_id == entreprise_id,
            )
        )
        is not None
    )


_VERIFICATEURS: dict[TypeEntitePieceJointe, Callable[[Session, uuid.UUID, uuid.UUID], bool]] = {
    TypeEntitePieceJointe.OBSERVATION_CLIENT: _observation_client_existe,
    TypeEntitePieceJointe.OBSERVATION_LIEU: _observation_lieu_existe,
    TypeEntitePieceJointe.TACHE: _tache_existe,
    TypeEntitePieceJointe.INCIDENT: _incident_existe,
}


def _verifier_entite_ou_404(
    db: Session,
    entreprise_id: uuid.UUID,
    type_entite: TypeEntitePieceJointe,
    entite_id: uuid.UUID,
) -> None:
    if not _VERIFICATEURS[type_entite](db, entreprise_id, entite_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entité '{type_entite.value}' introuvable pour cet entite_id.",
        )


def _get_piece_jointe_ou_404(
    db: Session, entreprise_id: uuid.UUID, piece_jointe_id: uuid.UUID
) -> PieceJointeORM:
    piece_jointe = db.scalar(
        select(PieceJointeORM).where(
            PieceJointeORM.id == piece_jointe_id, PieceJointeORM.entreprise_id == entreprise_id
        )
    )
    if piece_jointe is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Pièce jointe introuvable."
        )
    return piece_jointe


@router.post("", response_model=PieceJointeLecture, status_code=status.HTTP_201_CREATED)
async def creer_piece_jointe(
    type_entite: TypeEntitePieceJointe = Form(...),
    entite_id: uuid.UUID = Form(...),
    fichier: UploadFile = File(...),
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> PieceJointeORM:
    _verifier_entite_ou_404(db, entreprise_id, type_entite, entite_id)

    signature_attendue = _SIGNATURES.get(fichier.content_type or "")
    if signature_attendue is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Format de fichier non supporté (PNG, JPEG ou PDF uniquement).",
        )
    contenu = await fichier.read()
    if len(contenu) > _TAILLE_MAX_OCTETS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Fichier trop volumineux (10 Mo maximum).",
        )
    if not contenu.startswith(signature_attendue):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Le contenu du fichier ne correspond pas au format annoncé.",
        )

    piece_jointe = PieceJointeORM(
        entreprise_id=entreprise_id,
        type_entite=type_entite,
        entite_id=entite_id,
        nom_fichier=fichier.filename or "fichier",
        type_mime=fichier.content_type,
        taille_octets=len(contenu),
        contenu=contenu,
        cree_par_id=utilisateur.id,
    )
    db.add(piece_jointe)
    db.commit()
    db.refresh(piece_jointe)
    return piece_jointe


@router.get("", response_model=list[PieceJointeLecture])
def lister_pieces_jointes(
    type_entite: TypeEntitePieceJointe,
    entite_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[PieceJointeORM]:
    return list(
        db.scalars(
            select(PieceJointeORM)
            .where(
                PieceJointeORM.type_entite == type_entite,
                PieceJointeORM.entite_id == entite_id,
                PieceJointeORM.entreprise_id == entreprise_id,
            )
            .order_by(PieceJointeORM.cree_le.desc())
        )
    )


@router.get("/{piece_jointe_id}/contenu")
def lire_contenu_piece_jointe(
    piece_jointe_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> Response:
    piece_jointe = _get_piece_jointe_ou_404(db, entreprise_id, piece_jointe_id)
    return Response(content=piece_jointe.contenu, media_type=piece_jointe.type_mime)


@router.delete("/{piece_jointe_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_piece_jointe(
    piece_jointe_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> None:
    piece_jointe = _get_piece_jointe_ou_404(db, entreprise_id, piece_jointe_id)
    db.delete(piece_jointe)
    db.commit()
