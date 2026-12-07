from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import Employe


def _employe_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {"nom": "Alice Dupont"}
    payload.update(overrides)
    return payload


def test_responsable_peut_creer_un_employe(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/employes", json=_employe_payload())
    assert reponse.status_code == 201
    assert reponse.json()["nom"] == "Alice Dupont"


def test_employe_ne_peut_pas_creer_un_employe(en_tant_qu_employe: TestClient) -> None:
    assert en_tant_qu_employe.post("/employes", json=_employe_payload()).status_code == 403


def test_lister_les_employes_tries_par_nom(en_tant_que_responsable: TestClient) -> None:
    en_tant_que_responsable.post("/employes", json=_employe_payload(nom="Zoé"))
    en_tant_que_responsable.post("/employes", json=_employe_payload(nom="Alice"))
    reponse = en_tant_que_responsable.get("/employes")
    assert [e["nom"] for e in reponse.json()] == ["Alice", "Zoé"]


def test_lire_employe_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/employes/00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 404


def test_modifier_un_employe(en_tant_que_responsable: TestClient) -> None:
    employe_id = en_tant_que_responsable.post("/employes", json=_employe_payload()).json()["id"]
    reponse = en_tant_que_responsable.put(
        f"/employes/{employe_id}", json=_employe_payload(nom="Alice Martin")
    )
    assert reponse.status_code == 200
    assert reponse.json()["nom"] == "Alice Martin"


def test_mettre_a_la_corbeille_et_restaurer_un_employe(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = en_tant_que_responsable.post("/employes", json=_employe_payload()).json()["id"]

    reponse = en_tant_que_responsable.delete(f"/employes/{employe_id}")
    assert reponse.status_code == 200
    assert en_tant_que_responsable.get("/employes").json() == []

    reponse = en_tant_que_responsable.post(f"/employes/{employe_id}/restaurer")
    assert reponse.status_code == 200
    assert len(en_tant_que_responsable.get("/employes").json()) == 1


def test_mettre_deux_fois_a_la_corbeille_est_rejete(en_tant_que_responsable: TestClient) -> None:
    employe_id = en_tant_que_responsable.post("/employes", json=_employe_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/employes/{employe_id}")
    reponse = en_tant_que_responsable.delete(f"/employes/{employe_id}")
    assert reponse.status_code == 409


def test_creer_mission_avec_employe_a_la_corbeille_est_refuse(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = en_tant_que_responsable.post("/employes", json=_employe_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/employes/{employe_id}")
    journee_id = en_tant_que_responsable.post("/journees", json={"date": "2026-09-01"}).json()["id"]

    reponse = en_tant_que_responsable.post(
        "/missions",
        json={"nom": "Tournée A", "journee_id": journee_id, "employe_ids": [employe_id]},
    )
    assert reponse.status_code == 409


def test_taux_horaire_est_persiste(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/employes", json=_employe_payload(taux_horaire_eur=18.5)
    )
    assert reponse.status_code == 201
    assert reponse.json()["taux_horaire_eur"] == 18.5


def test_taux_horaire_negatif_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/employes", json=_employe_payload(taux_horaire_eur=-1.0)
    )
    assert reponse.status_code == 422


def test_taux_horaire_invisible_au_role_employe(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    """Voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — donnée sensible,
    proche d'une donnée de paie : `None` pour le rôle `employe`, même en manipulant directement
    la requête (garde-fou serveur), alors que le reste de la fiche employé reste visible."""
    employe_id = en_tant_que_responsable.post(
        "/employes", json=_employe_payload(taux_horaire_eur=18.5)
    ).json()["id"]

    assert (
        en_tant_que_responsable.get(f"/employes/{employe_id}").json()["taux_horaire_eur"] == 18.5
    )
    reponse_employe = en_tant_qu_employe.get(f"/employes/{employe_id}")
    assert reponse_employe.json()["taux_horaire_eur"] is None
    assert reponse_employe.json()["nom"] == "Alice Dupont"

    corps_liste = en_tant_qu_employe.get("/employes").json()
    assert corps_liste[0]["taux_horaire_eur"] is None


def test_restaurer_un_employe_pas_a_la_corbeille_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = en_tant_que_responsable.post("/employes", json=_employe_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(f"/employes/{employe_id}/restaurer")
    assert reponse.status_code == 404


def test_restaurer_un_employe_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    employe_id = en_tant_que_responsable.post("/employes", json=_employe_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/employes/{employe_id}")

    employe = db_session.get(Employe, employe_id)
    assert employe is not None
    employe.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/employes/{employe_id}/restaurer")
    assert reponse.status_code == 410
