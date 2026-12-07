"""Gestion d'erreur centralisée (voir development-rules.md) : messages utiles au client sans
exposer de détails internes (stack traces, requêtes SQL, chemins de fichiers).

Gestionnaires définis comme fonctions de module (pas de fermetures imbriquées) pour rester
directement testables unitairement, plutôt que de dépendre d'un scénario HTTP complet pour
déclencher chaque cas (voir engine/tests/test_placement.py pour le même principe appliqué à
la revalidation post-solveur).
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from engine.models import ModeleInvalideError
from engine.placement import PlacementInterneError

logger = logging.getLogger("cubiqq.api")


async def gerer_modele_invalide(request: Request, exc: ModeleInvalideError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": str(exc)}
    )


async def gerer_integrite(request: Request, exc: IntegrityError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "Cette ressource entre en conflit avec une donnée existante."},
    )


async def gerer_erreur_interne_placement(
    request: Request, exc: PlacementInterneError
) -> JSONResponse:
    logger.error("Bug du moteur de placement : %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Erreur interne lors du calcul du plan de chargement."},
    )


async def gerer_erreur_inattendue(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Erreur non gérée sur %s", request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Une erreur interne est survenue."},
    )


def enregistrer_gestionnaires_erreurs(app: FastAPI) -> None:
    app.exception_handler(ModeleInvalideError)(gerer_modele_invalide)
    app.exception_handler(IntegrityError)(gerer_integrite)
    app.exception_handler(PlacementInterneError)(gerer_erreur_interne_placement)
    app.exception_handler(Exception)(gerer_erreur_inattendue)
