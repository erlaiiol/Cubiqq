"""Exporte un instantané de la base de démo (voir `make demo`) vers des fichiers embarqués
dans l'app Flutter (`app/assets/demo_locale/`) — voir [phase Android
locale](../docs/phase/phase-16-demo-android-locale.md). Contrairement à `scripts/seed_demo.py`
(qui peuple une base Postgres), ce script **lit** une base de démo déjà peuplée via l'API HTTP
réelle (même client que l'app Flutter utiliserait), pour garantir que les données/SVG embarqués
sont fidèles octet pour octet à ce que produit vraiment le backend — aucune réimplémentation de
la sérialisation ou du rendu, on capture ce que l'API renvoie réellement.

Depuis la [phase 23](../docs/phase/phase-23-demo-android-enrichie.md) : exporte aussi le
catalogue produits/boîtes et le logo d'entreprise (bytes + type MIME, servis tels quels par
`LocalDemoHttpClient`). Les fiches PDF ne sont en revanche jamais exportées ici — elles sont
régénérées en direct côté Dart (`LocalDemoHttpClient`, `package:pdf`) à partir des données déjà
embarquées, pour rester dynamiques même si les données de démo changent après coup.

Usage :
    uv run python scripts/exporter_demo_locale.py

Suppose une API de démo déjà démarrée et joignable (voir Makefile, cible `demo-android` :
démarre l'API de démo temporairement le temps de l'export, la coupe ensuite — l'app installée
sur le téléphone n'a plus besoin d'aucun réseau après coup).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx

API_URL = os.environ.get("CUBIQQ_API_URL", "http://localhost:8001")
DEMO_EMAIL = os.environ["CUBIQQ_DEMO_EMAIL"]
DEMO_MOT_DE_PASSE = os.environ["CUBIQQ_DEMO_MOT_DE_PASSE"]

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_SORTIE = RACINE / "app" / "assets" / "demo_locale"
DOSSIER_SVG = DOSSIER_SORTIE / "svg"

# Ressources en JSON simple (GET liste, forme identique à ce que CubiqqRepository attend déjà).
RESSOURCES = [
    "camions",
    "blocs",
    "produits",
    "boites",
    "clients",
    "lieux",
    "journees",
    "employes",
    "missions",
    "trajets",
    "arrets",
    "taches",
]

_EXTENSION_PAR_MIME = {"image/png": "png", "image/jpeg": "jpg"}


def _exporter_logo(client: httpx.Client) -> dict[str, str] | None:
    reponse = client.get("/entreprise/logo")
    if reponse.status_code == 404:
        return None
    reponse.raise_for_status()
    type_mime = reponse.headers["content-type"]
    extension = _EXTENSION_PAR_MIME.get(type_mime, "bin")
    nom_fichier = f"entreprise_logo.{extension}"
    (DOSSIER_SORTIE / nom_fichier).write_bytes(reponse.content)
    return {"logo_fichier": nom_fichier, "logo_type_mime": type_mime}


def main() -> None:
    with httpx.Client(base_url=API_URL, timeout=30.0) as client:
        connexion = client.post(
            "/auth/connexion",
            data={"username": DEMO_EMAIL, "password": DEMO_MOT_DE_PASSE},
        )
        connexion.raise_for_status()
        jeton = connexion.json()["access_token"]
        client.headers["Authorization"] = f"Bearer {jeton}"

        utilisateur = client.get("/auth/moi").raise_for_status().json()

        donnees: dict[str, object] = {"utilisateur": utilisateur}
        for ressource in RESSOURCES:
            reponse = client.get(f"/{ressource}").raise_for_status().json()
            donnees[ressource] = reponse
            print(f"  {ressource}: {len(reponse)}")

        calculs = client.get("/calculs").raise_for_status().json()
        donnees["calculs"] = calculs
        print(f"  calculs: {len(calculs)}")

        DOSSIER_SORTIE.mkdir(parents=True, exist_ok=True)
        # Anciens logos exportés supprimés d'abord — sinon un logo supprimé côté API laisserait
        # un fichier orphelin trompeur dans l'app (même précaution que pour les SVG ci-dessous).
        for ancien in DOSSIER_SORTIE.glob("entreprise_logo.*"):
            ancien.unlink()
        entreprise = _exporter_logo(client)
        donnees["entreprise"] = entreprise
        print(f"  entreprise.logo: {'oui' if entreprise else 'aucun'}")

        DOSSIER_SVG.mkdir(parents=True, exist_ok=True)
        # Anciens SVG d'un export précédent supprimés d'abord — sinon un calcul/camion retiré
        # entre deux exports laisserait un fichier orphelin trompeur dans l'app.
        for ancien in DOSSIER_SVG.glob("*.svg"):
            ancien.unlink()

        nb_svg = 0
        for calcul in calculs:
            calcul_id = calcul["id"]
            for camion_id, plan in calcul["resultat"]["plans"].items():
                nb_etapes = len(plan.get("etapes", []))
                variantes: list[str | None] = [None, *range(nb_etapes)]
                for etape in variantes:
                    suffixe = "complet" if etape is None else f"etape{etape}"
                    requete = f"?etape={etape}" if etape is not None else ""
                    for vue in ("dessus", "arriere"):
                        chemin_api = (
                            f"/calculs/{calcul_id}/camions/{camion_id}/vue-{vue}.svg{requete}"
                        )
                        reponse = client.get(chemin_api)
                        if reponse.status_code != 200:
                            print(f"  ATTENTION : {chemin_api} -> {reponse.status_code}")
                            continue
                        nom_fichier = f"{calcul_id}_{camion_id}_{vue}_{suffixe}.svg"
                        (DOSSIER_SVG / nom_fichier).write_bytes(reponse.content)
                        nb_svg += 1
        print(f"  svg: {nb_svg}")

        (DOSSIER_SORTIE / "donnees.json").write_text(
            json.dumps(donnees, ensure_ascii=False, indent=None), encoding="utf-8"
        )
        print(f"==> Export écrit dans {DOSSIER_SORTIE}")


if __name__ == "__main__":
    try:
        main()
    except httpx.HTTPStatusError as exc:
        print(f"Échec export : {exc}", file=sys.stderr)
        sys.exit(1)
