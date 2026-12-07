"""Voir [phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md) — vérifie que
`valeur_totale_eur` est réellement calculé (pas seulement présent à 0.0 par défaut) sur les
réponses `GET`/`POST`/`PUT` de blocs/missions/trajets.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _creer_produit(client: TestClient, nom: str, prix_vente_unitaire_eur: float) -> str:
    reponse: str = client.post(
        "/produits",
        json={
            "nom": nom,
            "poids_unitaire_kg": 0.2,
            "longueur_cm": 8.0,
            "largeur_cm": 8.0,
            "hauteur_cm": 12.0,
            "stock_total": 200,
            "prix_achat_unitaire_eur": 0.0,
            "prix_vente_unitaire_eur": prix_vente_unitaire_eur,
        },
    ).json()["id"]
    return reponse


def _creer_bloc(client: TestClient, identifiant: str, composition: list[dict[str, object]]) -> str:
    reponse: str = client.post(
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
    ).json()["id"]
    return reponse


def _construire_mission_avec_bloc(
    client: TestClient, bloc_id: str, aussi_au_chargement: bool = False
) -> tuple[str, str]:
    """Renvoie `(mission_id, trajet_id)` d'une mission à un seul trajet/arrêt, `bloc_id` déposé
    à cet arrêt. Si `aussi_au_chargement`, le même bloc est aussi référencé par la tâche de
    chargement — pour vérifier la déduplication (le bloc ne doit être valorisé qu'une fois)."""
    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    camion_id = client.post(
        "/camions",
        json={
            "nom": "CAMION-VALO",
            "longueur_int_cm": 1000.0,
            "largeur_int_cm": 250.0,
            "hauteur_int_cm": 250.0,
            "largeur_porte_cm": 240.0,
            "hauteur_porte_cm": 240.0,
            "poids_max_kg": 10_000.0,
        },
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
            "bloc_ids": [bloc_id] if aussi_au_chargement else [],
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
            "bloc_ids": [bloc_id],
        },
    )
    return mission_id, trajet_id


def test_valeur_bloc_reflete_la_composition(en_tant_que_responsable: TestClient) -> None:
    produit_id = _creer_produit(
        en_tant_que_responsable, "Verre romain", prix_vente_unitaire_eur=1.5
    )
    bloc_id = _creer_bloc(
        en_tant_que_responsable, "BLOC-VALO", [{"produit_id": produit_id, "quantite": 10}]
    )
    reponse = en_tant_que_responsable.get(f"/blocs/{bloc_id}")
    assert reponse.json()["valeur_totale_eur"] == 15.0


def test_valeur_bloc_sans_composition_est_nulle(en_tant_que_responsable: TestClient) -> None:
    bloc_id = _creer_bloc(en_tant_que_responsable, "BLOC-VIDE", [])
    assert en_tant_que_responsable.get(f"/blocs/{bloc_id}").json()["valeur_totale_eur"] == 0.0


def test_valeur_mission_et_trajet_agregent_les_blocs_actifs(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(
        en_tant_que_responsable, "Verre romain", prix_vente_unitaire_eur=2.0
    )
    bloc_id = _creer_bloc(
        en_tant_que_responsable, "BLOC-MISSION", [{"produit_id": produit_id, "quantite": 5}]
    )
    mission_id, trajet_id = _construire_mission_avec_bloc(en_tant_que_responsable, bloc_id)

    reponse_mission = en_tant_que_responsable.get(f"/missions/{mission_id}")
    reponse_trajet = en_tant_que_responsable.get(f"/trajets/{trajet_id}")
    assert reponse_mission.json()["valeur_totale_eur"] == 10.0
    assert reponse_trajet.json()["valeur_totale_eur"] == 10.0


def test_valeur_mission_deduplique_un_bloc_reference_par_deux_taches(
    en_tant_que_responsable: TestClient,
) -> None:
    """Un bloc référencé à la fois par le chargement et le dépôt ne doit être compté qu'une
    fois — pas 2x sa valeur."""
    produit_id = _creer_produit(
        en_tant_que_responsable, "Verre romain", prix_vente_unitaire_eur=2.0
    )
    bloc_id = _creer_bloc(
        en_tant_que_responsable, "BLOC-DEDUP", [{"produit_id": produit_id, "quantite": 5}]
    )
    mission_id, _ = _construire_mission_avec_bloc(
        en_tant_que_responsable, bloc_id, aussi_au_chargement=True
    )

    reponse = en_tant_que_responsable.get(f"/missions/{mission_id}")
    assert reponse.json()["valeur_totale_eur"] == 10.0


def test_changer_le_prix_catalogue_ne_change_pas_la_valeur_dun_bloc_deja_cree(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir [phase 30](../docs/phase/phase-30-historisation-prix.md) — le prix est figé sur la
    ligne de composition à l'écriture du bloc, `api/valorisation.py` ne relit plus le
    catalogue."""
    produit_id = _creer_produit(
        en_tant_que_responsable, "Verre romain", prix_vente_unitaire_eur=1.5
    )
    bloc_id = _creer_bloc(
        en_tant_que_responsable, "BLOC-FIGE", [{"produit_id": produit_id, "quantite": 10}]
    )
    assert en_tant_que_responsable.get(f"/blocs/{bloc_id}").json()["valeur_totale_eur"] == 15.0

    en_tant_que_responsable.put(
        f"/produits/{produit_id}",
        json={
            "nom": "Verre romain",
            "poids_unitaire_kg": 0.2,
            "longueur_cm": 8.0,
            "largeur_cm": 8.0,
            "hauteur_cm": 12.0,
            "stock_total": 200,
            "prix_achat_unitaire_eur": 0.0,
            "prix_vente_unitaire_eur": 100.0,
        },
    )

    assert en_tant_que_responsable.get(f"/blocs/{bloc_id}").json()["valeur_totale_eur"] == 15.0


def test_un_nouveau_bloc_apres_changement_de_prix_reflete_le_nouveau_prix(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(
        en_tant_que_responsable, "Verre romain", prix_vente_unitaire_eur=1.5
    )
    en_tant_que_responsable.put(
        f"/produits/{produit_id}",
        json={
            "nom": "Verre romain",
            "poids_unitaire_kg": 0.2,
            "longueur_cm": 8.0,
            "largeur_cm": 8.0,
            "hauteur_cm": 12.0,
            "stock_total": 200,
            "prix_achat_unitaire_eur": 0.0,
            "prix_vente_unitaire_eur": 3.0,
        },
    )

    bloc_id = _creer_bloc(
        en_tant_que_responsable, "BLOC-NOUVEAU-PRIX", [{"produit_id": produit_id, "quantite": 10}]
    )
    assert en_tant_que_responsable.get(f"/blocs/{bloc_id}").json()["valeur_totale_eur"] == 30.0


def test_valeur_mission_sans_bloc_est_nulle(en_tant_que_responsable: TestClient) -> None:
    journee_id = en_tant_que_responsable.post("/journees", json={"date": "2026-09-01"}).json()[
        "id"
    ]
    employe_id = en_tant_que_responsable.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = en_tant_que_responsable.post(
        "/missions",
        json={"nom": "Tournée vide", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    reponse = en_tant_que_responsable.get(f"/missions/{mission_id}")
    assert reponse.json()["valeur_totale_eur"] == 0.0
