from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import LieuORM


def _lieu_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "nom": "Entrepôt Nord",
        "adresse": "12 rue des Docks, Lyon",
        "latitude": 45.75,
        "longitude": 4.85,
        "hauteur_quai_cm": 120.0,
        "tonnage_max_kg": 19000.0,
        "type_restriction_circulation": "interdit 8h-10h",
        "zone_faible_emission": True,
    }
    payload.update(overrides)
    return payload


def test_responsable_peut_creer_un_lieu(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/lieux", json=_lieu_payload())
    assert reponse.status_code == 201
    assert reponse.json()["nom"] == "Entrepôt Nord"
    assert reponse.json()["client_id"] is None


def test_employe_ne_peut_pas_creer_un_lieu(en_tant_qu_employe: TestClient) -> None:
    assert en_tant_qu_employe.post("/lieux", json=_lieu_payload()).status_code == 403


def test_lieu_rattache_a_un_client(en_tant_que_responsable: TestClient) -> None:
    client_id = en_tant_que_responsable.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    reponse = en_tant_que_responsable.post(
        "/lieux", json=_lieu_payload(client_id=client_id)
    )
    assert reponse.status_code == 201
    assert reponse.json()["client_id"] == client_id


def test_lieu_avec_client_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/lieux",
        json=_lieu_payload(client_id="00000000-0000-0000-0000-000000000000"),
    )
    assert reponse.status_code == 404


def test_lieu_avec_hauteur_quai_negative_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/lieux", json=_lieu_payload(hauteur_quai_cm=-10.0))
    assert reponse.status_code == 422


def test_un_meme_client_peut_avoir_plusieurs_lieux(en_tant_que_responsable: TestClient) -> None:
    client_id = en_tant_que_responsable.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    en_tant_que_responsable.post("/lieux", json=_lieu_payload(nom="Entrepôt Nord", client_id=client_id))
    en_tant_que_responsable.post("/lieux", json=_lieu_payload(nom="Entrepôt Sud", client_id=client_id))
    lieux = en_tant_que_responsable.get("/lieux").json()
    assert len({lieu["id"] for lieu in lieux if lieu["client_id"] == client_id}) == 2


def test_modifier_un_lieu(en_tant_que_responsable: TestClient) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    reponse = en_tant_que_responsable.put(
        f"/lieux/{lieu_id}", json=_lieu_payload(nom="Entrepôt Nord bis")
    )
    assert reponse.status_code == 200
    assert reponse.json()["nom"] == "Entrepôt Nord bis"


def test_lire_lieu_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/lieux/00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 404


def test_mettre_a_la_corbeille_et_restaurer_un_lieu(en_tant_que_responsable: TestClient) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]

    reponse = en_tant_que_responsable.delete(f"/lieux/{lieu_id}")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is not None
    assert en_tant_que_responsable.get("/lieux").json() == []

    reponse = en_tant_que_responsable.post(f"/lieux/{lieu_id}/restaurer")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is None


def test_restaurer_un_lieu_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/lieux/{lieu_id}")

    lieu = db_session.get(LieuORM, lieu_id)
    assert lieu is not None
    lieu.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/lieux/{lieu_id}/restaurer")
    assert reponse.status_code == 410


def test_creer_une_observation_lieu(en_tant_que_responsable: TestClient) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(
        f"/lieux/{lieu_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Quai encombré."},
    )
    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["lieu_id"] == lieu_id
    assert corps["categorie"] == "defaut"


def test_observation_lieu_avec_categorie_invalide_est_rejetee(
    en_tant_que_responsable: TestClient,
) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(
        f"/lieux/{lieu_id}/observations",
        json={"categorie": "comportement", "constate_le": "2026-09-01", "texte": "Test."},
    )
    assert reponse.status_code == 422


def test_employe_peut_creer_une_observation_lieu_declaree(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    """Voir [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md) — ouverture
    ciblée au rôle `EMPLOYE` pour la capture terrain, jamais pour le CRUD Lieu lui-même (voir
    `test_employe_ne_peut_pas_creer_un_lieu` ci-dessus, inchangé)."""
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    reponse = en_tant_qu_employe.post(
        f"/lieux/{lieu_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Quai encombré."},
    )
    assert reponse.status_code == 201
    assert reponse.json()["statut"] == "declaree"


def test_responsable_creant_une_observation_lieu_est_validee_demblee(
    en_tant_que_responsable: TestClient,
) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(
        f"/lieux/{lieu_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Quai encombré."},
    )
    assert reponse.status_code == 201
    assert reponse.json()["statut"] == "validee"


def test_employe_ne_peut_pas_valider_ni_rejeter_une_observation_lieu(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    observation_id = en_tant_qu_employe.post(
        f"/lieux/{lieu_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Quai encombré."},
    ).json()["id"]

    assert (
        en_tant_qu_employe.post(
            f"/lieux/{lieu_id}/observations/{observation_id}/valider"
        ).status_code
        == 403
    )
    assert (
        en_tant_qu_employe.post(
            f"/lieux/{lieu_id}/observations/{observation_id}/rejeter", json={}
        ).status_code
        == 403
    )


def test_responsable_peut_valider_et_rejeter_une_observation_lieu(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    observation_id = en_tant_qu_employe.post(
        f"/lieux/{lieu_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Quai encombré."},
    ).json()["id"]

    reponse = en_tant_que_responsable.post(
        f"/lieux/{lieu_id}/observations/{observation_id}/valider"
    )
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "validee"
    assert (
        en_tant_que_responsable.post(
            f"/lieux/{lieu_id}/observations/{observation_id}/valider"
        ).status_code
        == 409
    )


def test_observation_lieu_avec_tache_dune_autre_entreprise_renvoie_404(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    lieu_id = en_tant_que_autre_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    reponse = en_tant_que_autre_responsable.post(
        f"/lieux/{lieu_id}/observations",
        json={
            "categorie": "defaut",
            "constate_le": "2026-09-01",
            "texte": "Test.",
            "tache_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert reponse.status_code == 404


def test_lister_les_observations_dun_lieu(en_tant_que_responsable: TestClient) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    en_tant_que_responsable.post(
        f"/lieux/{lieu_id}/observations",
        json={"categorie": "qualite", "constate_le": "2026-09-01", "texte": "Accès facile."},
    )
    reponse = en_tant_que_responsable.get(f"/lieux/{lieu_id}/observations")
    assert reponse.status_code == 200
    assert len(reponse.json()) == 1


def _bloc_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "identifiant": "BLOC-1",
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


def test_bloc_rattache_a_un_lieu_formel(en_tant_que_responsable: TestClient) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    reponse = en_tant_que_responsable.post("/blocs", json=_bloc_payload(lieu_id=lieu_id))
    assert reponse.status_code == 201
    assert reponse.json()["lieu_id"] == lieu_id


def test_bloc_avec_lieu_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/blocs",
        json=_bloc_payload(lieu_id="00000000-0000-0000-0000-000000000000"),
    )
    assert reponse.status_code == 404


def test_bloc_sans_lieu_continue_de_fonctionner_avec_le_texte_libre(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.post("/blocs", json=_bloc_payload())
    assert reponse.status_code == 201
    assert reponse.json()["lieu_id"] is None
    assert reponse.json()["destination"] == "Lyon"


def test_arret_rattache_a_un_lieu_formel(en_tant_que_responsable: TestClient) -> None:
    lieu_id = en_tant_que_responsable.post("/lieux", json=_lieu_payload()).json()["id"]
    journee_id = en_tant_que_responsable.post("/journees", json={"date": "2026-09-01"}).json()[
        "id"
    ]
    employe_id = en_tant_que_responsable.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = en_tant_que_responsable.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    reponse = en_tant_que_responsable.post(
        "/arrets",
        json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0, "lieu_id": lieu_id},
    )
    assert reponse.status_code == 201
    assert reponse.json()["lieu_id"] == lieu_id
