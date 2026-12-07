from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import Journee


def _journee_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {"date": "2026-09-01"}
    payload.update(overrides)
    return payload


def test_responsable_peut_creer_une_journee(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/journees", json=_journee_payload())
    assert reponse.status_code == 201
    assert reponse.json()["date"] == "2026-09-01"


def test_employe_ne_peut_pas_creer_une_journee(en_tant_qu_employe: TestClient) -> None:
    assert en_tant_qu_employe.post("/journees", json=_journee_payload()).status_code == 403


def test_deux_journees_a_la_meme_date_est_rejete(en_tant_que_responsable: TestClient) -> None:
    en_tant_que_responsable.post("/journees", json=_journee_payload())
    reponse = en_tant_que_responsable.post("/journees", json=_journee_payload())
    assert reponse.status_code == 409


def test_lister_les_journees_triees_par_date(en_tant_que_responsable: TestClient) -> None:
    en_tant_que_responsable.post("/journees", json=_journee_payload(date="2026-09-05"))
    en_tant_que_responsable.post("/journees", json=_journee_payload(date="2026-09-02"))
    reponse = en_tant_que_responsable.get("/journees")
    assert [j["date"] for j in reponse.json()] == ["2026-09-02", "2026-09-05"]


def test_lire_journee_inexistante_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/journees/00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 404


def test_modifier_une_journee(en_tant_que_responsable: TestClient) -> None:
    journee_id = en_tant_que_responsable.post("/journees", json=_journee_payload()).json()["id"]
    reponse = en_tant_que_responsable.put(
        f"/journees/{journee_id}", json=_journee_payload(date="2026-09-10")
    )
    assert reponse.status_code == 200
    assert reponse.json()["date"] == "2026-09-10"


def test_mettre_a_la_corbeille_et_restaurer_une_journee(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = en_tant_que_responsable.post("/journees", json=_journee_payload()).json()["id"]

    reponse = en_tant_que_responsable.delete(f"/journees/{journee_id}")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is not None
    assert en_tant_que_responsable.get("/journees").json() == []
    assert len(en_tant_que_responsable.get("/journees?corbeille=true").json()) == 1

    reponse = en_tant_que_responsable.post(f"/journees/{journee_id}/restaurer")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is None
    assert len(en_tant_que_responsable.get("/journees").json()) == 1


def test_restaurer_une_journee_pas_a_la_corbeille_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = en_tant_que_responsable.post("/journees", json=_journee_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(f"/journees/{journee_id}/restaurer")
    assert reponse.status_code == 404


def test_restaurer_une_journee_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    journee_id = en_tant_que_responsable.post("/journees", json=_journee_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/journees/{journee_id}")

    journee = db_session.get(Journee, journee_id)
    assert journee is not None
    journee.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/journees/{journee_id}/restaurer")
    assert reponse.status_code == 410


def test_mettre_a_la_corbeille_une_journee_cache_ses_missions(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = en_tant_que_responsable.post("/journees", json=_journee_payload()).json()["id"]
    employe_id = en_tant_que_responsable.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = en_tant_que_responsable.post(
        "/missions",
        json={"nom": "Tournée A", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]

    en_tant_que_responsable.delete(f"/journees/{journee_id}")

    assert en_tant_que_responsable.get("/missions").json() == []
    mission_restant = en_tant_que_responsable.get(f"/missions/{mission_id}").json()
    assert mission_restant["supprime_le"] is not None


def test_restaurer_une_journee_ne_ressuscite_pas_une_mission_supprimee_independamment(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir phase 12 : une mission supprimée délibérément avant que la journée entière ne soit
    mise à la corbeille doit rester supprimée après restauration de la journée — la cascade de
    restauration ne doit résister que les enfants supprimés en même temps que le parent,
    jamais une suppression indépendante antérieure.
    """
    client = en_tant_que_responsable
    journee_id = client.post("/journees", json=_journee_payload()).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_a_id = client.post(
        "/missions",
        json={"nom": "Tournée A", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    mission_b_id = client.post(
        "/missions",
        json={"nom": "Tournée B", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]

    # Mission A supprimée indépendamment, avant la suppression de la journée entière.
    assert client.delete(f"/missions/{mission_a_id}").status_code == 200

    assert client.delete(f"/journees/{journee_id}").status_code == 200
    assert client.post(f"/journees/{journee_id}/restaurer").status_code == 200

    mission_a = client.get(f"/missions/{mission_a_id}").json()
    mission_b = client.get(f"/missions/{mission_b_id}").json()
    assert mission_a["supprime_le"] is not None
    assert mission_b["supprime_le"] is None


def test_creer_mission_sous_journee_a_la_corbeille_est_refuse(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = en_tant_que_responsable.post("/journees", json=_journee_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/journees/{journee_id}")
    employe_id = en_tant_que_responsable.post("/employes", json={"nom": "Alice"}).json()["id"]

    reponse = en_tant_que_responsable.post(
        "/missions",
        json={"nom": "Tournée A", "journee_id": journee_id, "employe_ids": [employe_id]},
    )
    assert reponse.status_code == 409
