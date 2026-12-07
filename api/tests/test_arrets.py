from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import Arret


def _creer_trajet(client: TestClient) -> str:
    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée matin", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id: str = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    return trajet_id


def test_responsable_peut_creer_un_arret(en_tant_que_responsable: TestClient) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    )
    assert reponse.status_code == 201
    assert reponse.json()["libelle"] == "Client Lyon"


def test_employe_ne_peut_pas_creer_un_arret(en_tant_qu_employe: TestClient) -> None:
    reponse = en_tant_qu_employe.post(
        "/arrets",
        json={
            "trajet_id": "00000000-0000-0000-0000-000000000000",
            "libelle": "Client Lyon",
            "rang": 0,
        },
    )
    assert reponse.status_code == 403


def test_creer_arret_avec_trajet_inexistant_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.post(
        "/arrets",
        json={
            "trajet_id": "00000000-0000-0000-0000-000000000000",
            "libelle": "Client Lyon",
            "rang": 0,
        },
    )
    assert reponse.status_code == 404


def test_deux_arrets_au_meme_rang_dans_le_meme_trajet_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    )
    reponse = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Marseille", "rang": 0}
    )
    assert reponse.status_code == 409


def test_modifier_un_arret(en_tant_que_responsable: TestClient) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    arret_id = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    reponse = en_tant_que_responsable.put(
        f"/arrets/{arret_id}",
        json={"trajet_id": trajet_id, "libelle": "Client Lyon Sud", "rang": 0},
    )
    assert reponse.status_code == 200
    assert reponse.json()["libelle"] == "Client Lyon Sud"


def test_lister_les_arrets_tries_par_rang(en_tant_que_responsable: TestClient) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Deuxième", "rang": 1}
    )
    en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Premier", "rang": 0}
    )
    reponse = en_tant_que_responsable.get("/arrets")
    assert [a["libelle"] for a in reponse.json()] == ["Premier", "Deuxième"]


def test_mettre_a_la_corbeille_et_restaurer_un_arret(en_tant_que_responsable: TestClient) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    arret_id = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]

    assert en_tant_que_responsable.delete(f"/arrets/{arret_id}").status_code == 200
    assert en_tant_que_responsable.get("/arrets").json() == []

    reponse = en_tant_que_responsable.post(f"/arrets/{arret_id}/restaurer")
    assert reponse.status_code == 200
    assert len(en_tant_que_responsable.get("/arrets").json()) == 1


def test_lire_arret_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/arrets/00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 404


def test_mettre_deux_fois_a_la_corbeille_un_arret_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    arret_id = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    en_tant_que_responsable.delete(f"/arrets/{arret_id}")

    reponse = en_tant_que_responsable.delete(f"/arrets/{arret_id}")
    assert reponse.status_code == 409


def test_restaurer_un_arret_pas_a_la_corbeille_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    arret_id = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]

    reponse = en_tant_que_responsable.post(f"/arrets/{arret_id}/restaurer")
    assert reponse.status_code == 404


def test_restaurer_un_arret_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    arret_id = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    en_tant_que_responsable.delete(f"/arrets/{arret_id}")

    arret = db_session.get(Arret, arret_id)
    assert arret is not None
    arret.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/arrets/{arret_id}/restaurer")
    assert reponse.status_code == 410
