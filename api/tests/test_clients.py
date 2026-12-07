from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import ClientORM


def _client_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "nom": "Hughes SAS",
        "contact_nom": "Jean Hughes",
        "contact_telephone": "0600000000",
        "delai_paiement_jours": 30,
        "remise_pourcentage": 5.0,
        "tarif_negocie_note": "Remise de 5% convenue à l'oral en 2026.",
    }
    payload.update(overrides)
    return payload


def test_responsable_peut_creer_un_client(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/clients", json=_client_payload())
    assert reponse.status_code == 201
    assert reponse.json()["nom"] == "Hughes SAS"
    assert reponse.json()["delai_paiement_jours"] == 30


def test_employe_ne_peut_pas_creer_un_client(en_tant_qu_employe: TestClient) -> None:
    assert en_tant_qu_employe.post("/clients", json=_client_payload()).status_code == 403


def test_employe_peut_lire_un_client(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]
    assert en_tant_qu_employe.get(f"/clients/{client_id}").status_code == 200


def test_client_avec_remise_hors_bornes_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/clients", json=_client_payload(remise_pourcentage=150.0)
    )
    assert reponse.status_code == 422


def test_client_avec_delai_paiement_negatif_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.post(
        "/clients", json=_client_payload(delai_paiement_jours=-1)
    )
    assert reponse.status_code == 422


def test_modifier_un_client(en_tant_que_responsable: TestClient) -> None:
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]
    reponse = en_tant_que_responsable.put(
        f"/clients/{client_id}", json=_client_payload(nom="Hughes Logistique")
    )
    assert reponse.status_code == 200
    assert reponse.json()["nom"] == "Hughes Logistique"


def test_lire_client_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/clients/00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 404


def test_mettre_a_la_corbeille_et_restaurer_un_client(
    en_tant_que_responsable: TestClient,
) -> None:
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]

    reponse = en_tant_que_responsable.delete(f"/clients/{client_id}")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is not None
    assert en_tant_que_responsable.get("/clients").json() == []
    assert len(en_tant_que_responsable.get("/clients?corbeille=true").json()) == 1

    reponse = en_tant_que_responsable.post(f"/clients/{client_id}/restaurer")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is None


def test_restaurer_un_client_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/clients/{client_id}")

    client = db_session.get(ClientORM, client_id)
    assert client is not None
    client.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/clients/{client_id}/restaurer")
    assert reponse.status_code == 410


def test_creer_une_observation_client(en_tant_que_responsable: TestClient) -> None:
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(
        f"/clients/{client_id}/observations",
        json={
            "categorie": "defaut",
            "score": 2,
            "constate_le": "2026-09-01",
            "texte": "Paye systématiquement en retard.",
        },
    )
    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["client_id"] == client_id
    assert corps["categorie"] == "defaut"
    assert corps["score"] == 2
    assert "cree_par_id" in corps


def test_employe_peut_creer_une_observation_client_declaree(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    """Voir [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md) — ouverture
    ciblée au rôle `EMPLOYE` pour la capture terrain, jamais pour le CRUD Client lui-même."""
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]
    reponse = en_tant_qu_employe.post(
        f"/clients/{client_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Litige."},
    )
    assert reponse.status_code == 201
    assert reponse.json()["statut"] == "declaree"


def test_responsable_creant_une_observation_client_est_validee_demblee(
    en_tant_que_responsable: TestClient,
) -> None:
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(
        f"/clients/{client_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Litige."},
    )
    assert reponse.status_code == 201
    assert reponse.json()["statut"] == "validee"


def test_employe_ne_peut_pas_valider_ni_rejeter_une_observation_client(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]
    observation_id = en_tant_qu_employe.post(
        f"/clients/{client_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Litige."},
    ).json()["id"]

    assert (
        en_tant_qu_employe.post(
            f"/clients/{client_id}/observations/{observation_id}/valider"
        ).status_code
        == 403
    )
    assert (
        en_tant_qu_employe.post(
            f"/clients/{client_id}/observations/{observation_id}/rejeter", json={}
        ).status_code
        == 403
    )


def test_responsable_peut_valider_et_rejeter_une_observation_client(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]
    observation_id = en_tant_qu_employe.post(
        f"/clients/{client_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Litige."},
    ).json()["id"]

    reponse = en_tant_que_responsable.post(
        f"/clients/{client_id}/observations/{observation_id}/valider"
    )
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "validee"

    # Une fois validée, un nouveau valider/rejeter est refusé (409).
    assert (
        en_tant_que_responsable.post(
            f"/clients/{client_id}/observations/{observation_id}/rejeter", json={}
        ).status_code
        == 409
    )

    observation_id_2 = en_tant_qu_employe.post(
        f"/clients/{client_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Autre litige."},
    ).json()["id"]
    reponse = en_tant_que_responsable.post(
        f"/clients/{client_id}/observations/{observation_id_2}/rejeter",
        json={"commentaire_rejet": "Non fondé."},
    )
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "rejetee"
    assert reponse.json()["commentaire_rejet"] == "Non fondé."


def test_observation_client_avec_score_hors_bornes_est_rejetee(
    en_tant_que_responsable: TestClient,
) -> None:
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(
        f"/clients/{client_id}/observations",
        json={
            "categorie": "qualite",
            "score": 6,
            "constate_le": "2026-09-01",
            "texte": "Toujours ponctuel.",
        },
    )
    assert reponse.status_code == 422


def test_observation_sur_client_inexistant_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.post(
        "/clients/00000000-0000-0000-0000-000000000000/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Litige."},
    )
    assert reponse.status_code == 404


def test_lister_les_observations_dun_client(en_tant_que_responsable: TestClient) -> None:
    client_id = en_tant_que_responsable.post("/clients", json=_client_payload()).json()["id"]
    en_tant_que_responsable.post(
        f"/clients/{client_id}/observations",
        json={"categorie": "qualite", "constate_le": "2026-09-01", "texte": "Ponctuel."},
    )
    en_tant_que_responsable.post(
        f"/clients/{client_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-02", "texte": "Litige."},
    )
    reponse = en_tant_que_responsable.get(f"/clients/{client_id}/observations")
    assert reponse.status_code == 200
    assert len(reponse.json()) == 2
