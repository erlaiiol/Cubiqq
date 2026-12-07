from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import ProduitORM


def _produit_payload(**overrides: object) -> dict[str, object]:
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
    return payload


def test_responsable_peut_creer_un_produit(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/produits", json=_produit_payload())
    assert reponse.status_code == 201
    assert reponse.json()["nom"] == "Verre romain"
    assert reponse.json()["stock_total"] == 200


def test_employe_ne_peut_pas_creer_un_produit(en_tant_qu_employe: TestClient) -> None:
    assert en_tant_qu_employe.post("/produits", json=_produit_payload()).status_code == 403


def test_produit_avec_dimension_negative_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.post(
        "/produits", json=_produit_payload(longueur_cm=-1.0)
    )
    assert reponse.status_code == 422


def test_produit_avec_stock_negatif_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/produits", json=_produit_payload(stock_total=-1))
    assert reponse.status_code == 422


def test_produit_avec_prix_achat_negatif_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/produits", json=_produit_payload(prix_achat_unitaire_eur=-1.0)
    )
    assert reponse.status_code == 422


def test_produit_avec_prix_vente_negatif_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/produits", json=_produit_payload(prix_vente_unitaire_eur=-1.0)
    )
    assert reponse.status_code == 422


def test_prix_achat_et_vente_sont_persistes(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/produits",
        json=_produit_payload(prix_achat_unitaire_eur=3.0, prix_vente_unitaire_eur=4.2),
    )
    assert reponse.status_code == 201
    assert reponse.json()["prix_achat_unitaire_eur"] == 3.0
    assert reponse.json()["prix_vente_unitaire_eur"] == 4.2


def test_modifier_un_produit(en_tant_que_responsable: TestClient) -> None:
    produit_id = en_tant_que_responsable.post("/produits", json=_produit_payload()).json()["id"]
    reponse = en_tant_que_responsable.put(
        f"/produits/{produit_id}", json=_produit_payload(stock_total=50)
    )
    assert reponse.status_code == 200
    assert reponse.json()["stock_total"] == 50


def test_lister_un_produit(en_tant_que_responsable: TestClient) -> None:
    en_tant_que_responsable.post("/produits", json=_produit_payload())
    assert len(en_tant_que_responsable.get("/produits").json()) == 1


def test_lire_produit_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/produits/00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 404


def test_mettre_a_la_corbeille_et_restaurer_un_produit(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = en_tant_que_responsable.post("/produits", json=_produit_payload()).json()["id"]

    reponse = en_tant_que_responsable.delete(f"/produits/{produit_id}")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is not None
    assert en_tant_que_responsable.get("/produits").json() == []
    assert len(en_tant_que_responsable.get("/produits?corbeille=true").json()) == 1

    reponse = en_tant_que_responsable.post(f"/produits/{produit_id}/restaurer")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is None
    assert len(en_tant_que_responsable.get("/produits").json()) == 1


def test_mettre_deux_fois_a_la_corbeille_un_produit_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = en_tant_que_responsable.post("/produits", json=_produit_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/produits/{produit_id}")
    reponse = en_tant_que_responsable.delete(f"/produits/{produit_id}")
    assert reponse.status_code == 409


def test_restaurer_un_produit_pas_a_la_corbeille_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = en_tant_que_responsable.post("/produits", json=_produit_payload()).json()["id"]
    reponse = en_tant_que_responsable.post(f"/produits/{produit_id}/restaurer")
    assert reponse.status_code == 404


def test_restaurer_un_produit_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    produit_id = en_tant_que_responsable.post("/produits", json=_produit_payload()).json()["id"]
    en_tant_que_responsable.delete(f"/produits/{produit_id}")

    produit = db_session.get(ProduitORM, produit_id)
    assert produit is not None
    produit.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/produits/{produit_id}/restaurer")
    assert reponse.status_code == 410
