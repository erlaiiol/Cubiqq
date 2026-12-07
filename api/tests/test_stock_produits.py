from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


def _creer_produit(client: TestClient, **overrides: object) -> str:
    payload: dict[str, object] = {
        "nom": "Verre romain",
        "poids_unitaire_kg": 0.2,
        "longueur_cm": 8.0,
        "largeur_cm": 8.0,
        "hauteur_cm": 12.0,
        "stock_total": 20,
        "prix_achat_unitaire_eur": 1.5,
        "prix_vente_unitaire_eur": 2.5,
    }
    payload.update(overrides)
    reponse: str = client.post("/produits", json=payload).json()["id"]
    return reponse


def _creer_bloc(client: TestClient, identifiant: str, **overrides: object) -> str:
    payload: dict[str, object] = {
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
    }
    payload.update(overrides)
    reponse: str = client.post("/blocs", json=payload).json()["id"]
    return reponse


def _creer_camion(client: TestClient) -> str:
    reponse: str = client.post(
        "/camions",
        json={
            "nom": "CAMION-1",
            "longueur_int_cm": 1000.0,
            "largeur_int_cm": 250.0,
            "hauteur_int_cm": 250.0,
            "largeur_porte_cm": 240.0,
            "hauteur_porte_cm": 240.0,
            "poids_max_kg": 10_000.0,
        },
    ).json()["id"]
    return reponse


def _construire_trajet_avec_arret(client: TestClient, date: str) -> tuple[str, str, str]:
    """Journée → mission → trajet → un arrêt — renvoie `(trajet_id, camion_id, arret_id)`."""
    journee_id = client.post("/journees", json={"date": date}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    camion_id = _creer_camion(client)
    arret_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client", "rang": 0}
    ).json()["id"]
    return trajet_id, camion_id, arret_id


def _deposer_bloc(
    client: TestClient,
    trajet_id: str,
    camion_id: str,
    arret_id: str,
    bloc_id: str,
    rang: int = 0,
) -> Any:
    # `Any` assumé : `.json()` est déjà implicitement `Any` partout ailleurs dans les tests de ce
    # projet (voir `test_composition.py`) — une annotation `dict[str, object]` ici casserait
    # `len(...)` sur les champs lus par l'appelant sous mypy strict.
    return client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": rang,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_id],
        },
    ).json()


def test_depot_sans_risque_de_rupture_ne_genere_aucun_avertissement(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(en_tant_que_responsable, stock_total=20)
    bloc_id = _creer_bloc(
        en_tant_que_responsable,
        "BLOC-1",
        composition=[{"produit_id": produit_id, "quantite": 15}],
    )
    trajet_id, camion_id, arret_id = _construire_trajet_avec_arret(
        en_tant_que_responsable, "2026-09-01"
    )

    tache = _deposer_bloc(en_tant_que_responsable, trajet_id, camion_id, arret_id, bloc_id)
    assert tache["avertissements_stock"] == []


def test_depot_qui_depasse_le_stock_declenche_un_avertissement_non_bloquant(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(en_tant_que_responsable, stock_total=20)
    bloc_id = _creer_bloc(
        en_tant_que_responsable,
        "BLOC-1",
        composition=[{"produit_id": produit_id, "quantite": 25}],
    )
    trajet_id, camion_id, arret_id = _construire_trajet_avec_arret(
        en_tant_que_responsable, "2026-09-01"
    )

    reponse = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": 0,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_id],
        },
    )
    # Jamais bloquant : la tâche est bien créée (201), l'avertissement est informatif.
    assert reponse.status_code == 201
    assert len(reponse.json()["avertissements_stock"]) == 1


def test_recuperation_et_chargement_ne_declenchent_jamais_d_avertissement(
    en_tant_que_responsable: TestClient,
) -> None:
    """Seul un dépôt fait sortir du stock — une récupération ne peut jamais provoquer de
    rupture (voir api/stock_produits.py::avertissements_rupture_pour_tache)."""
    produit_id = _creer_produit(en_tant_que_responsable, stock_total=5)
    bloc_id = _creer_bloc(
        en_tant_que_responsable,
        "BLOC-1",
        composition=[{"produit_id": produit_id, "quantite": 100}],
    )
    trajet_id, camion_id, arret_id = _construire_trajet_avec_arret(
        en_tant_que_responsable, "2026-09-01"
    )

    reponse = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "recuperation",
            "rang": 0,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_id],
        },
    )
    assert reponse.json()["avertissements_stock"] == []


def test_deficit_intermediaire_est_detecte_meme_si_le_solde_final_redevient_positif(
    en_tant_que_responsable: TestClient,
) -> None:
    """Trois missions à des dates différentes : dépôt J1 (15), récupération J3 (20) créés
    d'abord, puis dépôt J2 (10) en dernier. Le solde chronologique (20 -15 -10 +20) redevient
    positif au final, mais descend à -5 entre J2 et J3 — l'avertissement doit porter sur cette
    projection bornée à la date de la tâche en cours de création (J2), pas sur le solde final
    global qui ignorerait à tort ce déficit intermédiaire.
    """
    produit_id = _creer_produit(en_tant_que_responsable, stock_total=20)

    bloc_j1 = _creer_bloc(
        en_tant_que_responsable,
        "BLOC-J1",
        composition=[{"produit_id": produit_id, "quantite": 15}],
    )
    trajet_j1, camion_j1, arret_j1 = _construire_trajet_avec_arret(
        en_tant_que_responsable, "2026-09-01"
    )
    reponse_j1 = _deposer_bloc(en_tant_que_responsable, trajet_j1, camion_j1, arret_j1, bloc_j1)
    assert reponse_j1["avertissements_stock"] == []

    bloc_j3 = _creer_bloc(
        en_tant_que_responsable,
        "BLOC-J3",
        composition=[{"produit_id": produit_id, "quantite": 20}],
    )
    trajet_j3, camion_j3, arret_j3 = _construire_trajet_avec_arret(
        en_tant_que_responsable, "2026-09-03"
    )
    en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_j3,
            "type_tache": "recuperation",
            "rang": 0,
            "camion_id": camion_j3,
            "arret_id": arret_j3,
            "bloc_ids": [bloc_j3],
        },
    )

    bloc_j2 = _creer_bloc(
        en_tant_que_responsable,
        "BLOC-J2",
        composition=[{"produit_id": produit_id, "quantite": 10}],
    )
    trajet_j2, camion_j2, arret_j2 = _construire_trajet_avec_arret(
        en_tant_que_responsable, "2026-09-02"
    )
    reponse_j2 = _deposer_bloc(en_tant_que_responsable, trajet_j2, camion_j2, arret_j2, bloc_j2)

    assert len(reponse_j2["avertissements_stock"]) == 1
