"""Gestion du logo de l'entreprise (voir
[phase 19](../docs/phase/phase-19-fiches-pdf-logistiques.md), scopé par tenant depuis la
[phase 24](../docs/phase/phase-24-multi-tenant-fondations.md)) — affiché en en-tête des fiches
PDF générées (`api/fiches_pdf.py`). Un logo par entreprise cliente, pas par client final (voir
`api/entreprise.py::obtenir_entreprise`).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from api.database import get_db
from api.entreprise import obtenir_entreprise
from api.models import RoleUtilisateur
from api.security import exiger_role
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/entreprise", tags=["entreprise"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)

_TAILLE_MAX_OCTETS = 2 * 1024 * 1024

# Type MIME déclaré par le client -> signature d'octets attendue en tête de fichier. Ne jamais se
# fier uniquement au `content_type` fourni par le client (voir development-rules.md, "validation
# des entrées côté serveur systématique") : un client pourrait déclarer `image/png` pour
# n'importe quel contenu.
_SIGNATURES: dict[str, bytes] = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}


@router.get("/logo")
def lire_logo(
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> Response:
    entreprise = obtenir_entreprise(db, entreprise_id)
    if entreprise.logo is None or entreprise.logo_type_mime is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aucun logo configuré.")
    return Response(content=entreprise.logo, media_type=entreprise.logo_type_mime)


@router.put("/logo", status_code=status.HTTP_204_NO_CONTENT)
async def definir_logo(
    fichier: UploadFile = File(...),
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> None:
    signature_attendue = _SIGNATURES.get(fichier.content_type or "")
    if signature_attendue is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Format d'image non supporté (PNG ou JPEG uniquement).",
        )
    contenu = await fichier.read()
    if len(contenu) > _TAILLE_MAX_OCTETS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Logo trop volumineux (2 Mo maximum).",
        )
    if not contenu.startswith(signature_attendue):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Le contenu du fichier ne correspond pas au format annoncé.",
        )

    entreprise = obtenir_entreprise(db, entreprise_id)
    entreprise.logo = contenu
    entreprise.logo_type_mime = fichier.content_type
    db.commit()


@router.delete("/logo", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_logo(
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> None:
    entreprise = obtenir_entreprise(db, entreprise_id)
    entreprise.logo = None
    entreprise.logo_type_mime = None
    db.commit()
