"""Sert la page de pilotage de la démo commerciale (voir Makefile, cible `demo-commerciale`, et
docs/phase/phase-39-demo-virtuelle-commerciale.md) : fichiers statiques de `demo-commerciale/`,
plus deux points d'entrée minimaux propres à cet outillage de démo — jamais exposés par `api/`,
qui reste l'API produit réelle :

- `GET /config` : renvoie les URLs/ports réellement utilisés par cette exécution (lus depuis
  l'environnement, posés par le Makefile), pour que `script.js` n'ait aucune valeur en dur.
- `POST /reset` : rejoue `scripts/reset_demo_commerciale.py` en local pour le bouton
  "recommencer" de la page de pilotage.

Bibliothèque standard uniquement (`http.server`), cohérent avec le périmètre volontairement
minimal de cet outillage de démo/test — pas un vrai service à faire évoluer.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_PILOTE = RACINE / "demo-commerciale"


class GestionnairePilote(SimpleHTTPRequestHandler):
    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, directory=str(DOSSIER_PILOTE), **kwargs)  # type: ignore[arg-type]

    def do_GET(self) -> None:  # noqa: N802 - signature imposée par la stdlib
        if self.path == "/config":
            self._repondre_config()
            return
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802 - signature imposée par la stdlib
        if self.path == "/reset":
            self._reinitialiser()
            return
        self.send_error(404)

    def _repondre_json(self, code: int, donnees: dict[str, object]) -> None:
        corps = json.dumps(donnees).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def _repondre_config(self) -> None:
        self._repondre_json(
            200,
            {
                "apiBaseUrl": os.environ["DEMO_COMMERCIALE_API_URL"],
                "webManagerUrl": os.environ["DEMO_COMMERCIALE_WEB_MANAGER_URL"],
                "mobileUrl": os.environ["DEMO_COMMERCIALE_MOBILE_URL"],
                "demoEmail": os.environ["DEMO_COMMERCIALE_DEMO_EMAIL"],
                "demoMotDePasse": os.environ["DEMO_COMMERCIALE_DEMO_MOT_DE_PASSE"],
            },
        )

    def _reinitialiser(self) -> None:
        resultat = subprocess.run(
            [sys.executable, str(RACINE / "scripts" / "reset_demo_commerciale.py")],
            env=os.environ.copy(),
            capture_output=True,
            text=True,
        )
        reussi = resultat.returncode == 0
        self._repondre_json(
            200 if reussi else 500,
            {"ok": reussi, "sortie": resultat.stdout, "erreur": resultat.stderr},
        )

    def log_message(self, format_message: str, *args: object) -> None:  # noqa: A002
        sys.stderr.write(f"[demo-commerciale] {format_message % args}\n")


def main() -> None:
    port = int(os.environ.get("DEMO_COMMERCIALE_PILOTE_PORT", "5761"))
    serveur = ThreadingHTTPServer(("localhost", port), GestionnairePilote)
    print(f"==> Page de pilotage sur http://localhost:{port}")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
