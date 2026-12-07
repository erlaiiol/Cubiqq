"""Configuration de l'API, lue depuis l'environnement (voir development-rules.md : aucun
secret en dur dans le code source).
"""

from __future__ import annotations

import logging

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("cubiqq.api")

# Valeur de repli pour le développement local uniquement (voir `make dev`/`make demo`, qui ne
# positionnent jamais `CUBIQQ_JWT_SECRET`) — jamais destinée à un usage réel : n'importe qui
# la lisant dans le code source peut forger un jeton JWT valide pour n'importe quel compte.
# `Settings` avertit bruyamment ci-dessous si elle est encore utilisée au démarrage (voir
# docs/phase/phase-12-securite-fiabilite.md) — pas un échec bloquant tant qu'aucun
# environnement de production réel n'existe pour ce projet, à durcir le jour où il en existera.
JWT_SECRET_PAR_DEFAUT = "changez-moi-en-production-avec-un-secret-genere-aleatoirement"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CUBIQQ_")

    database_url: str = "postgresql+psycopg://cubiqq:cubiqq@localhost:5432/cubiqq"
    jwt_secret: str = JWT_SECRET_PAR_DEFAUT
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 60 * 12
    # Flutter web (`flutter run -d chrome`) sert l'app sur un port localhost aléatoire ; en
    # développement, on autorise tout localhost plutôt que de deviner le port exact. À
    # resserrer explicitement en production (voir development-rules.md).
    cors_origins: list[str] = ["http://localhost", "http://127.0.0.1"]
    cors_allow_any_localhost_port: bool = True


def avertir_si_secret_jwt_par_defaut(parametres: Settings) -> None:
    if parametres.jwt_secret != JWT_SECRET_PAR_DEFAUT:
        return
    message = (
        "CUBIQQ_JWT_SECRET n'est pas définie : l'API utilise le secret JWT par défaut, "
        "visible dans le code source — n'importe qui peut forger un jeton valide pour "
        "n'importe quel compte, y compris responsable logistique. À corriger avant tout "
        "déploiement réel (voir docs/phase/phase-12-securite-fiabilite.md)."
    )
    # `flush=True` : sans lui, stdout est bufferisé en bloc (pas ligne par ligne) dès qu'il
    # est redirigé vers un fichier plutôt qu'un terminal — l'avertissement resterait invisible
    # tant que le buffer ne se vide pas, à l'exact opposé du but recherché. Constaté
    # réellement en vérification manuelle (voir phase 12) : sans `flush=True`, seule la ligne
    # de `logger.warning` apparaissait dans le fichier de logs, jamais celle du `print`.
    print(f"\n{'!' * 70}\n! ATTENTION SÉCURITÉ : {message}\n{'!' * 70}\n", flush=True)
    logger.warning(message)


settings = Settings()
avertir_si_secret_jwt_par_defaut(settings)
