from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import BlocORM


def _bloc_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "identifiant": "BLOC-014",
        "type_mobilite": "palette",
        "longueur_cm": 120.0,
        "largeur_cm": 80.0,
        "hauteur_cm": 100.0,
        "poids_kg": 82.0,
        "destination": "Lyon",
        "orientation_autorisee": True,
        "empilable": False,
        "fixation_contenu": "sangle",
    }
    payload.update(overrides)
    return payload


def test_responsable_peut_creer_un_bloc(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/blocs", json=_bloc_payload())
    assert reponse.status_code == 201
    assert reponse.json()["identifiant"] == "BLOC-014"


def test_employe_ne_peut_pas_creer_un_bloc(en_tant_qu_employe: TestClient) -> None:
    assert en_tant_qu_employe.post("/blocs", json=_bloc_payload()).status_code == 403


def test_bloc_empilable_sans_charge_max_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/blocs", json=_bloc_payload(empilable=True, charge_max_supportee_kg=None)
    )
    assert reponse.status_code == 422


def test_bloc_peut_etre_lie_a_un_camion(en_tant_que_responsable: TestClient) -> None:
    camion_payload = {
        "nom": "CAMION-1",
        "longueur_int_cm": 1000.0,
        "largeur_int_cm": 250.0,
        "hauteur_int_cm": 250.0,
        "largeur_porte_cm": 240.0,
        "hauteur_porte_cm": 240.0,
        "poids_max_kg": 10_000.0,
    }
    camion_id = en_tant_que_responsable.post("/camions", json=camion_payload).json()["id"]
    reponse = en_tant_que_responsable.post("/blocs", json=_bloc_payload(camion_id=camion_id))
    assert reponse.status_code == 201
    assert reponse.json()["camion_id"] == camion_id


def test_modifier_un_bloc(en_tant_que_responsable: TestClient) -> None:
    bloc_id = en_tant_que_responsable.post("/blocs", json=_bloc_payload()).json()["id"]
    reponse = en_tant_que_responsable.put(
        f"/blocs/{bloc_id}", json=_bloc_payload(destination="Marseille")
    )
    assert reponse.status_code == 200
    assert reponse.json()["destination"] == "Marseille"


def test_lister_un_bloc(en_tant_que_responsable: TestClient) -> None:
    en_tant_que_responsable.post("/blocs", json=_bloc_payload())
    assert len(en_tant_que_responsable.get("/blocs").json()) == 1


def test_lire_bloc_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/blocs/00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 404


def test_bloc_cree_a_le_statut_a_la_maison_par_defaut(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.post("/blocs", json=_bloc_payload())
    assert reponse.json()["statut"] == "a_la_maison"


def test_mettre_a_la_corbeille_et_restaurer_un_bloc(en_tant_que_responsable: TestClient) -> None:
    bloc_id = en_tant_que_responsable.post("/blocs", json=_bloc_payload()).json()["id"]

    reponse = en_tant_que_responsable.delete(f"/blocs/{bloc_id}")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is not None
    assert en_tant_que_responsable.get("/blocs").json() == []
    assert len(en_tant_que_responsable.get("/blocs?corbeille=true").json()) == 1

    reponse = en_tant_que_responsable.post(f"/blocs/{bloc_id}/restaurer")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is None
    assert len(en_tant_que_responsable.get("/blocs").json()) == 1


def test_mettre_deux_fois_a_la_corbeille_un_bloc_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    bloc_id = en_tant_que_responsable.post("/blocs", json=_bloc_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/blocs/{bloc_id}")
    reponse = en_tant_que_responsable.delete(f"/blocs/{bloc_id}")
    assert reponse.status_code == 409


def test_restaurer_un_bloc_pas_a_la_corbeille_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    bloc_id = en_tant_que_responsable.post("/blocs", json=_bloc_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(f"/blocs/{bloc_id}/restaurer")
    assert reponse.status_code == 404


def test_restaurer_un_bloc_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    bloc_id = en_tant_que_responsable.post("/blocs", json=_bloc_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/blocs/{bloc_id}")

    bloc = db_session.get(BlocORM, bloc_id)
    assert bloc is not None
    bloc.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/blocs/{bloc_id}/restaurer")
    assert reponse.status_code == 410
