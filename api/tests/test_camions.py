from __future__ import annotations

from fastapi.testclient import TestClient


def _camion_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "nom": "CAMION-1",
        "longueur_int_cm": 1000.0,
        "largeur_int_cm": 250.0,
        "hauteur_int_cm": 250.0,
        "largeur_porte_cm": 240.0,
        "hauteur_porte_cm": 240.0,
        "poids_max_kg": 10_000.0,
    }
    payload.update(overrides)
    return payload


def test_responsable_peut_creer_un_camion(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/camions", json=_camion_payload())
    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["nom"] == "CAMION-1"
    assert "id" in corps


def test_employe_ne_peut_pas_creer_un_camion(en_tant_qu_employe: TestClient) -> None:
    reponse = en_tant_qu_employe.post("/camions", json=_camion_payload())
    assert reponse.status_code == 403


def test_creation_avec_dimensions_invalides_est_rejetee(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.post("/camions", json=_camion_payload(longueur_int_cm=-5.0))
    assert reponse.status_code == 422


def test_employe_peut_lister_les_camions(en_tant_que_responsable: TestClient) -> None:
    en_tant_que_responsable.post("/camions", json=_camion_payload())
    reponse = en_tant_que_responsable.get("/camions")
    assert reponse.status_code == 200
    assert len(reponse.json()) == 1


def test_lire_camion_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/camions/00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 404


def test_modifier_un_camion(en_tant_que_responsable: TestClient) -> None:
    camion_id = en_tant_que_responsable.post("/camions", json=_camion_payload()).json()["id"]
    reponse = en_tant_que_responsable.put(
        f"/camions/{camion_id}", json=_camion_payload(nom="CAMION-1-RENOMME")
    )
    assert reponse.status_code == 200
    assert reponse.json()["nom"] == "CAMION-1-RENOMME"


def test_supprimer_un_camion(en_tant_que_responsable: TestClient) -> None:
    camion_id = en_tant_que_responsable.post("/camions", json=_camion_payload()).json()["id"]
    assert en_tant_que_responsable.delete(f"/camions/{camion_id}").status_code == 204
    assert en_tant_que_responsable.get(f"/camions/{camion_id}").status_code == 404


def test_creation_avec_essieux_valides(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/camions",
        json=_camion_payload(
            essieux=[
                {"position_cm": 0.0, "charge_max_kg": 1000.0},
                {"position_cm": 1000.0, "charge_max_kg": 1500.0},
            ]
        ),
    )
    assert reponse.status_code == 201
    assert reponse.json()["essieux"] == [
        {"position_cm": 0.0, "charge_max_kg": 1000.0},
        {"position_cm": 1000.0, "charge_max_kg": 1500.0},
    ]


def test_essieu_au_dela_de_la_longueur_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/camions",
        json=_camion_payload(essieux=[{"position_cm": 1500.0, "charge_max_kg": 1000.0}]),
    )
    assert reponse.status_code == 422


def test_couts_exploitation_sont_persistes(en_tant_que_responsable: TestClient) -> None:
    """Voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — nullables et
    cumulables, pas une donnée sensible (contrairement au taux horaire employé)."""
    reponse = en_tant_que_responsable.post(
        "/camions",
        json=_camion_payload(cout_par_km_eur=0.35, cout_fixe_journalier_eur=80.0),
    )
    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["cout_par_km_eur"] == 0.35
    assert corps["cout_fixe_journalier_eur"] == 80.0


def test_cout_par_km_negatif_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/camions", json=_camion_payload(cout_par_km_eur=-0.1)
    )
    assert reponse.status_code == 422


def test_deux_essieux_a_la_meme_position_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/camions",
        json=_camion_payload(
            essieux=[
                {"position_cm": 100.0, "charge_max_kg": 1000.0},
                {"position_cm": 100.0, "charge_max_kg": 1200.0},
            ]
        ),
    )
    assert reponse.status_code == 422
