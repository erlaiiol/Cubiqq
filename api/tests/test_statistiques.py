"""Voir [phase 21](../docs/phase/phase-21-statistiques-comptables.md)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _creer_camion(client: TestClient, nom: str = "CAMION-1") -> str:
    reponse = client.post(
        "/camions",
        json={
            "nom": nom,
            "longueur_int_cm": 1000.0,
            "largeur_int_cm": 250.0,
            "hauteur_int_cm": 250.0,
            "largeur_porte_cm": 240.0,
            "hauteur_porte_cm": 240.0,
            "poids_max_kg": 10_000.0,
        },
    )
    assert reponse.status_code == 201, reponse.text
    return str(reponse.json()["id"])


def _creer_produit(client: TestClient, prix_vente_unitaire_eur: float) -> str:
    reponse = client.post(
        "/produits",
        json={
            "nom": "Verre romain",
            "poids_unitaire_kg": 0.2,
            "longueur_cm": 8.0,
            "largeur_cm": 8.0,
            "hauteur_cm": 12.0,
            "stock_total": 200,
            "prix_achat_unitaire_eur": 0.0,
            "prix_vente_unitaire_eur": prix_vente_unitaire_eur,
        },
    )
    assert reponse.status_code == 201, reponse.text
    return str(reponse.json()["id"])


def _creer_bloc(
    client: TestClient, identifiant: str, composition: list[dict[str, object]]
) -> str:
    reponse = client.post(
        "/blocs",
        json={
            "identifiant": identifiant,
            "type_mobilite": "palette",
            "longueur_cm": 100.0,
            "largeur_cm": 100.0,
            "hauteur_cm": 100.0,
            "poids_kg": 50.0,
            "destination": "Lyon",
            "orientation_autorisee": True,
            "empilable": False,
            "fixation_contenu": "sangle",
            "composition": composition,
        },
    )
    assert reponse.status_code == 201, reponse.text
    return str(reponse.json()["id"])


def _construire_mission(
    client: TestClient, date: str, camion_id: str, bloc_1: str, bloc_2: str
) -> str:
    journee_id = client.post("/journees", json={"date": date}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    arret_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]

    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": 1,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_1, bloc_2],
        },
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "dechargement",
            "rang": 2,
            "camion_id": camion_id,
        },
    )
    return str(mission_id)


def test_statistiques_par_journee_agrege_valeur_et_poids(
    en_tant_que_responsable: TestClient,
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    produit_id = _creer_produit(en_tant_que_responsable, prix_vente_unitaire_eur=1.0)
    bloc_1 = _creer_bloc(
        en_tant_que_responsable, "BLOC-1", [{"produit_id": produit_id, "quantite": 10}]
    )
    bloc_2 = _creer_bloc(
        en_tant_que_responsable, "BLOC-2", [{"produit_id": produit_id, "quantite": 5}]
    )
    mission_id = _construire_mission(
        en_tant_que_responsable, "2026-09-01", camion_id, bloc_1, bloc_2
    )
    calcul = en_tant_que_responsable.post("/calculs", json={"mission_id": mission_id})
    assert calcul.status_code == 201, calcul.text

    reponse = en_tant_que_responsable.get(
        "/statistiques/comptabilite", params={"debut": "2026-09-01", "fin": "2026-09-01"}
    )
    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()

    assert corps["par_journee"] == [
        {
            "date": "2026-09-01",
            "nb_missions": 1,
            # 10 verres + 5 verres à 1 EUR = 15 EUR.
            "valeur_totale_eur": 15.0,
            # bloc_1 (50 kg) + bloc_2 (50 kg), dédupliqués (référencés par une seule tâche ici).
            "poids_total_kg": 100.0,
        }
    ]

    assert len(corps["par_camion"]) == 1
    stats_camion = corps["par_camion"][0]
    assert stats_camion["camion_id"] == camion_id
    assert stats_camion["camion_nom"] == "CAMION-1"
    assert stats_camion["nb_etapes"] >= 1
    # 100 kg de blocs au maximum pour un camion à 10 000 kg de charge max : le taux moyen sur
    # les étapes du rejeu ne peut jamais dépasser 100/10000 = 0.01 (certaines étapes sont vides).
    assert 0 < stats_camion["taux_remplissage_poids_moyen"] <= 0.01
    # 2 blocs de 1 m3 chacun pour un camion de 62.5 m3 utiles (1000x250x250 cm) : ratio max 2/62.5.
    assert 0 < stats_camion["taux_remplissage_volume_moyen"] <= (2 / 62.5)


def test_statistiques_hors_intervalle_est_exclue(en_tant_que_responsable: TestClient) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_1 = _creer_bloc(en_tant_que_responsable, "BLOC-1", [])
    bloc_2 = _creer_bloc(en_tant_que_responsable, "BLOC-2", [])
    mission_id = _construire_mission(
        en_tant_que_responsable, "2026-09-05", camion_id, bloc_1, bloc_2
    )
    en_tant_que_responsable.post("/calculs", json={"mission_id": mission_id})

    reponse = en_tant_que_responsable.get(
        "/statistiques/comptabilite", params={"debut": "2026-09-01", "fin": "2026-09-01"}
    )
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["par_journee"] == []
    assert corps["par_camion"] == []


def test_statistiques_dedupliquent_un_bloc_reference_par_deux_taches(
    en_tant_que_responsable: TestClient,
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable, "BLOC-DEDUP", [])
    journee_id = en_tant_que_responsable.post("/journees", json={"date": "2026-09-02"}).json()[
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
    arret_id = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "bloc_ids": [bloc_id],
        },
    )
    en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": 1,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_id],
        },
    )

    reponse = en_tant_que_responsable.get(
        "/statistiques/comptabilite", params={"debut": "2026-09-02", "fin": "2026-09-02"}
    )
    assert reponse.json()["par_journee"][0]["poids_total_kg"] == 50.0


def test_statistiques_refusees_a_un_employe(en_tant_qu_employe: TestClient) -> None:
    reponse = en_tant_qu_employe.get(
        "/statistiques/comptabilite", params={"debut": "2026-09-01", "fin": "2026-09-01"}
    )
    assert reponse.status_code == 403
