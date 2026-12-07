"""Teste directement les gestionnaires d'erreur centralisés (voir development-rules.md) : ils
doivent renvoyer le bon code HTTP et ne jamais exposer de détail interne, indépendamment de
savoir si un scénario HTTP réel les déclenche facilement (voir engine/tests/test_placement.py
pour le même principe appliqué à la revalidation post-solveur du moteur).
"""

from __future__ import annotations

import asyncio
import json

from fastapi import Request
from sqlalchemy.exc import IntegrityError

from api.exceptions import (
    gerer_erreur_inattendue,
    gerer_erreur_interne_placement,
    gerer_integrite,
    gerer_modele_invalide,
)
from engine.models import ModeleInvalideError
from engine.placement import PlacementInterneError


def _requete_factice() -> Request:
    return Request(scope={"type": "http", "path": "/test", "headers": []})


def test_gerer_modele_invalide_renvoie_422_avec_le_message() -> None:
    reponse = asyncio.run(
        gerer_modele_invalide(_requete_factice(), ModeleInvalideError("dimensions invalides"))
    )
    assert reponse.status_code == 422
    assert json.loads(bytes(reponse.body)) == {"detail": "dimensions invalides"}


def test_gerer_integrite_renvoie_409_sans_details_sql() -> None:
    exc = IntegrityError("INSERT INTO utilisateurs ...", {}, Exception("duplicate key"))
    reponse = asyncio.run(gerer_integrite(_requete_factice(), exc))
    assert reponse.status_code == 409
    corps = json.loads(bytes(reponse.body))
    assert "INSERT" not in corps["detail"]
    assert "duplicate key" not in corps["detail"]


def test_gerer_erreur_interne_placement_renvoie_500_generique() -> None:
    reponse = asyncio.run(
        gerer_erreur_interne_placement(
            _requete_factice(), PlacementInterneError("les blocs B1 et B2 se chevauchent")
        )
    )
    assert reponse.status_code == 500
    corps = json.loads(bytes(reponse.body))
    assert "B1" not in corps["detail"]


def test_gerer_erreur_inattendue_renvoie_500_sans_stack_trace() -> None:
    exc = RuntimeError("chemin/secret.py")
    reponse = asyncio.run(gerer_erreur_inattendue(_requete_factice(), exc))
    assert reponse.status_code == 500
    corps = json.loads(bytes(reponse.body))
    assert "secret.py" not in corps["detail"]
