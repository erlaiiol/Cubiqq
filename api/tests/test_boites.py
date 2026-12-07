from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import BoiteORM


def _produit_id(client: TestClient, **overrides: object) -> str:
    payload: dict[str, object] = {
        "nom": "Verre romain",
        "poids_unitaire_kg": 0.2,
        "longueur_cm": 8.0,
        "largeur_cm": 8.0,
        "hauteur_cm": 12.0,
        "stock_total": 200,
        "prix_achat_unitaire_eur": 1.5,
        "prix_vente_unitaire_eur": 2.5,
    }
    payload.update(overrides)
    reponse = client.post("/produits", json=payload)
    result: str = reponse.json()["id"]
    return result


def _boite_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "nom": "Boîte 12 verres",
        "longueur_cm": 40.0,
        "largeur_cm": 30.0,
        "hauteur_cm": 25.0,
        "poids_kg": 1.0,
        "stock_total": 10,
        "capacites": [],
        "prix_unitaire_eur": 3.0,
    }
    payload.update(overrides)
    return payload


def test_responsable_peut_creer_une_boite(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/boites", json=_boite_payload())
    assert reponse.status_code == 201
    assert reponse.json()["nom"] == "Boîte 12 verres"
    assert reponse.json()["capacites"] == []


def test_employe_ne_peut_pas_creer_une_boite(en_tant_qu_employe: TestClient) -> None:
    assert en_tant_qu_employe.post("/boites", json=_boite_payload()).status_code == 403


def test_boite_avec_dimension_negative_est_rejetee(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/boites", json=_boite_payload(longueur_cm=-1.0))
    assert reponse.status_code == 422


def test_boite_avec_prix_negatif_est_rejetee(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/boites", json=_boite_payload(prix_unitaire_eur=-1.0)
    )
    assert reponse.status_code == 422


def test_creer_une_boite_avec_capacites(en_tant_que_responsable: TestClient) -> None:
    produit_id = _produit_id(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/boites",
        json=_boite_payload(capacites=[{"produit_id": produit_id, "quantite_max": 12}]),
    )
    assert reponse.status_code == 201
    capacites = reponse.json()["capacites"]
    assert capacites == [{"produit_id": produit_id, "quantite_max": 12}]


def test_capacite_avec_quantite_max_non_positive_est_rejetee(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _produit_id(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/boites",
        json=_boite_payload(capacites=[{"produit_id": produit_id, "quantite_max": 0}]),
    )
    assert reponse.status_code == 422


def test_modifier_une_boite_remplace_integralement_les_capacites(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_1 = _produit_id(en_tant_que_responsable, nom="Verre A")
    produit_2 = _produit_id(en_tant_que_responsable, nom="Verre B")
    boite_id = en_tant_que_responsable.post(
        "/boites",
        json=_boite_payload(capacites=[{"produit_id": produit_1, "quantite_max": 12}]),
    ).json()["id"]

    reponse = en_tant_que_responsable.put(
        f"/boites/{boite_id}",
        json=_boite_payload(capacites=[{"produit_id": produit_2, "quantite_max": 6}]),
    )
    assert reponse.status_code == 200
    assert reponse.json()["capacites"] == [{"produit_id": produit_2, "quantite_max": 6}]


def test_lister_une_boite(en_tant_que_responsable: TestClient) -> None:
    en_tant_que_responsable.post("/boites", json=_boite_payload())
    assert len(en_tant_que_responsable.get("/boites").json()) == 1


def test_lire_boite_inexistante_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/boites/00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 404


def test_mettre_a_la_corbeille_et_restaurer_une_boite(
    en_tant_que_responsable: TestClient,
) -> None:
    boite_id = en_tant_que_responsable.post("/boites", json=_boite_payload()).json()["id"]

    reponse = en_tant_que_responsable.delete(f"/boites/{boite_id}")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is not None
    assert en_tant_que_responsable.get("/boites").json() == []
    assert len(en_tant_que_responsable.get("/boites?corbeille=true").json()) == 1

    reponse = en_tant_que_responsable.post(f"/boites/{boite_id}/restaurer")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is None
    assert len(en_tant_que_responsable.get("/boites").json()) == 1


def test_mettre_deux_fois_a_la_corbeille_une_boite_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    boite_id = en_tant_que_responsable.post("/boites", json=_boite_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/boites/{boite_id}")
    reponse = en_tant_que_responsable.delete(f"/boites/{boite_id}")
    assert reponse.status_code == 409


def test_restaurer_une_boite_pas_a_la_corbeille_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    boite_id = en_tant_que_responsable.post("/boites", json=_boite_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(f"/boites/{boite_id}/restaurer")
    assert reponse.status_code == 404


def test_restaurer_une_boite_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    boite_id = en_tant_que_responsable.post("/boites", json=_boite_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/boites/{boite_id}")

    boite = db_session.get(BoiteORM, boite_id)
    assert boite is not None
    boite.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/boites/{boite_id}/restaurer")
    assert reponse.status_code == 410
