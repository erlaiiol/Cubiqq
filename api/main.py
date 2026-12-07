"""Point d'entrée FastAPI (voir [phase 5](../docs/phase/phase-5-application-mobile.md))."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.config import settings
from api.exceptions import enregistrer_gestionnaires_erreurs
from api.routers import (
    admin,
    arrets,
    auth,
    blocs,
    boites,
    calculs,
    camions,
    clients,
    comptes_provisionnes,
    declarations_perte,
    employes,
    entreprise,
    incidents,
    journees,
    lieux,
    missions,
    pieces_jointes,
    produits,
    statistiques,
    taches,
    trajets,
)


def creer_application() -> FastAPI:
    app = FastAPI(title="Cubiqq API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=(
            r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
            if settings.cors_allow_any_localhost_port
            else None
        ),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    enregistrer_gestionnaires_erreurs(app)
    app.include_router(auth.router)
    app.include_router(admin.router)
    app.include_router(entreprise.router)
    app.include_router(comptes_provisionnes.router)
    app.include_router(camions.router)
    app.include_router(blocs.router)
    app.include_router(produits.router)
    app.include_router(boites.router)
    app.include_router(clients.router)
    app.include_router(lieux.router)
    app.include_router(journees.router)
    app.include_router(employes.router)
    app.include_router(missions.router)
    app.include_router(trajets.router)
    app.include_router(arrets.router)
    app.include_router(taches.router)
    app.include_router(pieces_jointes.router)
    app.include_router(incidents.router)
    app.include_router(declarations_perte.router)
    app.include_router(calculs.router)
    app.include_router(statistiques.router)  # en dernier, dépend logiquement du reste
    return app


app = creer_application()
