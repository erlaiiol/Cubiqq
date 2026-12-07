"""Crée le tout premier compte `ADMIN` directement en base (voir
[phase 24](../docs/phase/phase-24-multi-tenant-fondations.md)) — il n'existe volontairement
aucune inscription libre-service dans l'API : seule une personne ayant déjà accès à la base
doit pouvoir créer ce compte de bootstrap. Un compte `ADMIN` n'est rattaché à aucune entreprise
cliente (`entreprise_id` NULL) et n'a accès qu'aux routes admin de la
[phase 25](../docs/phase/phase-25-api-admin-entreprises.md) — la création d'un compte
`RESPONSABLE_LOGISTIQUE` passe désormais par cette API admin, plus par ce script (voir
[phase 12](../docs/phase/phase-12-securite-fiabilite.md), pas d'inscription libre-service).

Usage :
    uv run python scripts/creer_utilisateur.py EMAIL MOT_DE_PASSE
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pydantic import ValidationError  # noqa: E402
from sqlalchemy import select  # noqa: E402

from api.database import SessionLocal  # noqa: E402
from api.models import RoleUtilisateur, Utilisateur  # noqa: E402
from api.schemas import UtilisateurCreation  # noqa: E402
from api.security import hacher_mot_de_passe  # noqa: E402


def main() -> None:
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)

    email, mot_de_passe = sys.argv[1], sys.argv[2]

    try:
        donnees = UtilisateurCreation.model_validate(
            {"email": email, "mot_de_passe": mot_de_passe}
        )
    except ValidationError as exc:
        print(f"Identifiants invalides :\n{exc}")
        sys.exit(1)

    db = SessionLocal()
    try:
        if db.scalar(select(Utilisateur).where(Utilisateur.email == donnees.email)) is not None:
            print(f"Un compte existe déjà pour {donnees.email}.")
            sys.exit(1)

        utilisateur = Utilisateur(
            email=donnees.email,
            mot_de_passe_hache=hacher_mot_de_passe(donnees.mot_de_passe),
            role=RoleUtilisateur.ADMIN,
            entreprise_id=None,
        )
        db.add(utilisateur)
        db.commit()
        print(f"Compte admin créé : {donnees.email}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
