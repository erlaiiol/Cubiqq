from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from api.database import get_db


def test_get_db_fournit_une_session_et_la_ferme() -> None:
    generateur = get_db()
    session = next(generateur)
    assert isinstance(session, Session)
    assert session.execute(text("SELECT 1")).scalar() == 1

    # Épuiser le générateur exécute le bloc `finally` (fermeture de la session).
    try:
        next(generateur)
    except StopIteration:
        pass
