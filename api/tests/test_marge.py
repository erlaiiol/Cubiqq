"""Voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — `marge_totale_eur`
d'un trajet/d'une mission, dérivée de la valeur transportée (`api/valorisation.py`) et des
coûts figés sur chaque tâche exécutée + frais divers du trajet (`api/marge.py`), jamais stockée.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _creer_produit(client: TestClient, prix_vente_unitaire_eur: float) -> str:
    reponse: str = client.post(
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
    ).json()["id"]
    return reponse


def _creer_bloc(client: TestClient, identifiant: str, produit_id: str, quantite: int) -> str:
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
            "composition": [{"produit_id": produit_id, "quantite": quantite}],
        },
    ).json()["id"]
    return reponse


def _creer_camion(
    client: TestClient, cout_par_km_eur: float | None, cout_fixe_journalier_eur: float | None
) -> str:
    camion_id: str = client.post(
        "/camions",
        json={
            "nom": "CAMION-MARGE",
            "longueur_int_cm": 1000.0,
            "largeur_int_cm": 250.0,
            "hauteur_int_cm": 250.0,
            "largeur_porte_cm": 240.0,
            "hauteur_porte_cm": 240.0,
            "poids_max_kg": 10_000.0,
            "cout_par_km_eur": cout_par_km_eur,
            "cout_fixe_journalier_eur": cout_fixe_journalier_eur,
        },
    ).json()["id"]
    return camion_id


def _construire_trajet_avec_depot(
    client: TestClient,
    *,
    prix_vente_unitaire_eur: float,
    quantite: int,
    distance_km: float | None,
    cout_par_km_eur: float | None,
    cout_fixe_journalier_eur: float | None,
    taux_horaire_eur: float | None,
    duree_chargement_h: float,
    duree_depot_h: float,
) -> tuple[str, str]:
    """Un trajet à deux tâches exécutées (chargement puis dépôt d'un bloc chez un client),
    même camion/employé sur les deux. Renvoie `(mission_id, trajet_id)`."""
    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = client.post(
        "/employes", json={"nom": "Alice", "taux_horaire_eur": taux_horaire_eur}
    ).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id = client.post(
        "/trajets",
        json={"mission_id": mission_id, "nom": "Trajet A", "distance_km": distance_km},
    ).json()["id"]
    camion_id = _creer_camion(client, cout_par_km_eur, cout_fixe_journalier_eur)
    arret_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    produit_id = _creer_produit(client, prix_vente_unitaire_eur)
    bloc_id = _creer_bloc(client, "BLOC-MARGE", produit_id, quantite)

    chargement_id = client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    ).json()["id"]
    client.put(
        f"/taches/{chargement_id}",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "execute_par_id": employe_id,
            "debute_le": "2026-09-01T08:00:00Z",
            "termine_le": f"2026-09-01T{8 + duree_chargement_h:02.0f}:00:00Z",
        },
    )
    depot_id = client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": 1,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_id],
        },
    ).json()["id"]
    client.put(
        f"/taches/{depot_id}",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": 1,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_id],
            "execute_par_id": employe_id,
            "debute_le": "2026-09-01T09:00:00Z",
            "termine_le": f"2026-09-01T{9 + duree_depot_h:02.0f}:00:00Z",
        },
    )
    return mission_id, trajet_id


def test_marge_trajet_reflete_valeur_moins_couts(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    _, trajet_id = _construire_trajet_avec_depot(
        c,
        prix_vente_unitaire_eur=10.0,
        quantite=3,
        distance_km=100.0,
        cout_par_km_eur=2.0,
        cout_fixe_journalier_eur=50.0,
        taux_horaire_eur=15.0,
        duree_chargement_h=1.0,
        duree_depot_h=2.0,
    )

    # Calcul manuel : valeur = 3 x 10 EUR = 30 EUR.
    # Coût par tâche exécutée = fixe (50) + variable (2 x 100 km = 200) + main d'œuvre
    # (durée x 15 EUR/h) — chargement (1h -> 15) et dépôt (2h -> 30).
    # cout = (50 + 200 + 15) + (50 + 200 + 30) = 265 + 280 = 545.
    reponse = c.get(f"/trajets/{trajet_id}")
    assert reponse.json()["valeur_totale_eur"] == 30.0
    assert reponse.json()["marge_totale_eur"] == 30.0 - 545.0


def test_marge_trajet_integre_les_frais_divers(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    _, trajet_id = _construire_trajet_avec_depot(
        c,
        prix_vente_unitaire_eur=100.0,
        quantite=1,
        distance_km=None,
        cout_par_km_eur=None,
        cout_fixe_journalier_eur=None,
        taux_horaire_eur=None,
        duree_chargement_h=1.0,
        duree_depot_h=1.0,
    )
    c.post(
        f"/trajets/{trajet_id}/frais",
        json={"categorie": "peage", "montant_eur": 12.0, "constate_le": "2026-09-01"},
    )
    c.post(
        f"/trajets/{trajet_id}/frais",
        json={"categorie": "amende", "montant_eur": 8.0, "constate_le": "2026-09-01"},
    )

    reponse = c.get(f"/trajets/{trajet_id}").json()
    assert reponse["valeur_totale_eur"] == 100.0
    # Aucun coût camion/main d'œuvre (tous `None`) — seuls les frais divers (12 + 8 = 20).
    assert reponse["marge_totale_eur"] == 100.0 - 20.0


def test_tache_non_executee_est_exclue_du_cout(en_tant_que_responsable: TestClient) -> None:
    """Voir la Definition of Done de
    [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — une tâche sans
    `debute_le`/`termine_le` n'entre jamais dans le coût, même si son camion a un coût
    d'exploitation renseigné."""
    c = en_tant_que_responsable
    journee_id = c.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = c.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = c.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id = c.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A", "distance_km": 50.0}
    ).json()["id"]
    camion_id = _creer_camion(c, cout_par_km_eur=1.0, cout_fixe_journalier_eur=30.0)
    c.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    )

    reponse = c.get(f"/trajets/{trajet_id}").json()
    assert reponse["marge_totale_eur"] == 0.0


def test_marge_mission_agrege_ses_trajets(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    mission_id, trajet_id = _construire_trajet_avec_depot(
        c,
        prix_vente_unitaire_eur=10.0,
        quantite=3,
        distance_km=100.0,
        cout_par_km_eur=2.0,
        cout_fixe_journalier_eur=50.0,
        taux_horaire_eur=15.0,
        duree_chargement_h=1.0,
        duree_depot_h=2.0,
    )
    marge_trajet = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]
    marge_mission = c.get(f"/missions/{mission_id}").json()["marge_totale_eur"]
    assert marge_mission == marge_trajet


def test_marge_invisible_au_role_employe_sur_trajet_et_mission(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    """Voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — garde-fou serveur
    explicite, `valeur_totale_eur` reste visible (déjà ouvert avant cette phase)."""
    c = en_tant_que_responsable
    mission_id, trajet_id = _construire_trajet_avec_depot(
        c,
        prix_vente_unitaire_eur=10.0,
        quantite=3,
        distance_km=100.0,
        cout_par_km_eur=2.0,
        cout_fixe_journalier_eur=50.0,
        taux_horaire_eur=15.0,
        duree_chargement_h=1.0,
        duree_depot_h=2.0,
    )

    corps_trajet = en_tant_qu_employe.get(f"/trajets/{trajet_id}").json()
    assert corps_trajet["marge_totale_eur"] is None
    assert corps_trajet["valeur_totale_eur"] == 30.0

    corps_mission = en_tant_qu_employe.get(f"/missions/{mission_id}").json()
    assert corps_mission["marge_totale_eur"] is None
    assert corps_mission["valeur_totale_eur"] == 30.0

    corps_liste = en_tant_qu_employe.get("/trajets").json()
    assert corps_liste[0]["marge_totale_eur"] is None


def test_frais_trajet_isolation_entreprise(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    trajet_id = _creer_trajet_simple(en_tant_que_responsable)

    reponse = en_tant_que_autre_responsable.post(
        f"/trajets/{trajet_id}/frais",
        json={"categorie": "peage", "montant_eur": 10.0, "constate_le": "2026-09-01"},
    )
    assert reponse.status_code == 404

    reponse = en_tant_que_autre_responsable.get(f"/trajets/{trajet_id}/frais")
    assert reponse.status_code == 404


def _creer_trajet_simple(client: TestClient) -> str:
    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id: str = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    return trajet_id
