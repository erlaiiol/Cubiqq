"""Voir [phase 29](../docs/phase/phase-29-historique-valeur-client.md) — fiche client à 360° :
valeur/fréquence/tendance dérivées, employés réellement rencontrés (`Tache.execute_par_id`,
pas `Mission.employes`), et `statut_relation` ajustable indépendamment des indicateurs
calculés.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _creer_produit(client: TestClient, prix_vente_unitaire_eur: float = 2.0) -> str:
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


def _creer_camion(client: TestClient) -> str:
    camion_id: str = client.post(
        "/camions",
        json={
            "nom": "CAMION-HIST",
            "longueur_int_cm": 1000.0,
            "largeur_int_cm": 250.0,
            "hauteur_int_cm": 250.0,
            "largeur_porte_cm": 240.0,
            "hauteur_porte_cm": 240.0,
            "poids_max_kg": 10_000.0,
        },
    ).json()["id"]
    return camion_id


def _livraison_au_client(
    client: TestClient,
    lieu_id: str,
    bloc_id: str,
    date_journee: str,
    employe_executant_id: str | None,
    autres_employe_ids: list[str] | None = None,
) -> str:
    """Crée une mission à un seul trajet/arrêt (rattaché à `lieu_id`) avec une tâche de dépôt
    du bloc donné, exécutée par `employe_executant_id` (peut différer des autres employés de
    la mission — c'est précisément ce que `Tache.execute_par_id` doit capturer). Renvoie
    `tache_id`."""
    employe_ids = list(autres_employe_ids or [])
    if employe_executant_id is not None and employe_executant_id not in employe_ids:
        employe_ids.append(employe_executant_id)
    if not employe_ids:
        # `MissionEcriture.employe_ids` exige au moins un employé — sans exécutant à tester,
        # un employé de remplissage suffit (il n'apparaît jamais dans `execute_par_id`).
        employe_ids.append(client.post("/employes", json={"nom": "Remplissage"}).json()["id"])
    journee_id = client.post("/journees", json={"date": date_journee}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": employe_ids},
    ).json()["id"]
    trajet_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    camion_id = _creer_camion(client)
    arret_id = client.post(
        "/arrets",
        json={"trajet_id": trajet_id, "libelle": "Client", "rang": 0, "lieu_id": lieu_id},
    ).json()["id"]
    tache_id: str = client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": 0,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_id],
            "execute_par_id": employe_executant_id,
        },
    ).json()["id"]
    return tache_id


def test_historique_client_agrege_valeur_et_livraisons(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    client_id = c.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    lieu_id = c.post("/lieux", json={"nom": "Entrepôt Nord", "client_id": client_id}).json()["id"]
    produit_id = _creer_produit(c, prix_vente_unitaire_eur=2.0)
    bloc_id = _creer_bloc(c, "BLOC-HIST-1", produit_id, quantite=5)
    alice_id = c.post("/employes", json={"nom": "Alice"}).json()["id"]

    _livraison_au_client(c, lieu_id, bloc_id, "2026-09-01", alice_id)

    reponse = c.get(f"/clients/{client_id}/historique")
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["valeur_totale_eur"] == 10.0
    assert corps["nb_livraisons"] == 1
    assert corps["valeur_six_derniers_mois_eur"] == 10.0
    assert corps["valeur_six_mois_precedents_eur"] == 0.0
    # Aucune tâche exécutée (pas de `debute_le`/`termine_le`) : aucun coût figé, la marge égale
    # la valeur (voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)).
    assert corps["marge_totale_eur"] == 10.0


def test_historique_client_reflete_execute_par_id_pas_tous_les_employes_de_la_mission(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    client_id = c.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    lieu_id = c.post("/lieux", json={"nom": "Entrepôt Nord", "client_id": client_id}).json()["id"]
    produit_id = _creer_produit(c)
    bloc_id = _creer_bloc(c, "BLOC-HIST-2", produit_id, quantite=1)
    alice_id = c.post("/employes", json={"nom": "Alice"}).json()["id"]
    bob_id = c.post("/employes", json={"nom": "Bob"}).json()["id"]

    _livraison_au_client(
        c, lieu_id, bloc_id, "2026-09-01", alice_id, autres_employe_ids=[bob_id]
    )

    employes_rencontres = c.get(f"/clients/{client_id}/historique").json()["employes_rencontres"]
    assert len(employes_rencontres) == 1
    assert employes_rencontres[0]["employe_id"] == alice_id
    assert employes_rencontres[0]["employe_nom"] == "Alice"
    assert employes_rencontres[0]["nb_taches"] == 1


def test_historique_client_tendance_separe_les_fenetres_de_six_mois(
    en_tant_que_responsable: TestClient,
) -> None:
    """Aujourd'hui est fixé à 2026-09-19 (voir prompt système) : une livraison le 2026-01-01
    (~261 jours avant) tombe dans la fenêtre "6 mois précédents", une livraison en 2024
    (>364 jours avant) n'entre dans aucune des deux fenêtres mais reste comptée dans le total.
    """
    c = en_tant_que_responsable
    client_id = c.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    lieu_id = c.post("/lieux", json={"nom": "Entrepôt Nord", "client_id": client_id}).json()["id"]
    produit_id = _creer_produit(c, prix_vente_unitaire_eur=1.0)
    bloc_recent = _creer_bloc(c, "BLOC-RECENT", produit_id, quantite=1)
    bloc_precedent = _creer_bloc(c, "BLOC-PRECEDENT", produit_id, quantite=1)
    bloc_ancien = _creer_bloc(c, "BLOC-ANCIEN", produit_id, quantite=1)

    _livraison_au_client(c, lieu_id, bloc_recent, "2026-09-01", None)
    _livraison_au_client(c, lieu_id, bloc_precedent, "2026-01-01", None)
    _livraison_au_client(c, lieu_id, bloc_ancien, "2024-06-01", None)

    corps = c.get(f"/clients/{client_id}/historique").json()
    assert corps["nb_livraisons"] == 3
    assert corps["valeur_totale_eur"] == 3.0
    assert corps["valeur_six_derniers_mois_eur"] == 1.0
    assert corps["valeur_six_mois_precedents_eur"] == 1.0


def test_historique_dun_client_sans_livraison_est_vide(
    en_tant_que_responsable: TestClient,
) -> None:
    client_id = en_tant_que_responsable.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    corps = en_tant_que_responsable.get(f"/clients/{client_id}/historique").json()
    assert corps == {
        "valeur_totale_eur": 0.0,
        "nb_livraisons": 0,
        "valeur_six_derniers_mois_eur": 0.0,
        "valeur_six_mois_precedents_eur": 0.0,
        "employes_rencontres": [],
        "marge_totale_eur": 0.0,
    }


def test_historique_client_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get(
        "/clients/00000000-0000-0000-0000-000000000000/historique"
    )
    assert reponse.status_code == 404


def test_isolation_entreprise_sur_lhistorique_et_le_statut_relation(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    """Voir docs/phase/phase-38-durcissement-multi-tenant-doc.md — les deux endpoints étaient
    déjà correctement scopés dans le code (`get_client_ou_404`) mais jamais couverts par un
    test d'isolation dédié avant cette phase."""
    client_id = en_tant_que_responsable.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]

    assert (
        en_tant_que_autre_responsable.get(f"/clients/{client_id}/historique").status_code == 404
    )
    assert (
        en_tant_que_autre_responsable.patch(
            f"/clients/{client_id}/statut-relation", json={"statut_relation": "a_risque"}
        ).status_code
        == 404
    )


def test_marge_client_invisible_au_role_employe(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    """Voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — `marge_totale_eur`
    est `None` pour un compte `employe`, même en interrogeant directement l'endpoint (garde-fou
    serveur, pas seulement une omission côté UI) ; `valeur_totale_eur` reste visible (déjà
    ouvert avant cette phase)."""
    c = en_tant_que_responsable
    client_id = c.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    lieu_id = c.post("/lieux", json={"nom": "Entrepôt Nord", "client_id": client_id}).json()["id"]
    produit_id = _creer_produit(c, prix_vente_unitaire_eur=2.0)
    bloc_id = _creer_bloc(c, "BLOC-MARGE-EMPLOYE", produit_id, quantite=5)
    _livraison_au_client(c, lieu_id, bloc_id, "2026-09-01", None)

    corps_responsable = c.get(f"/clients/{client_id}/historique").json()
    assert corps_responsable["marge_totale_eur"] == 10.0

    corps_employe = en_tant_qu_employe.get(f"/clients/{client_id}/historique").json()
    assert corps_employe["marge_totale_eur"] is None
    assert corps_employe["valeur_totale_eur"] == 10.0


def test_execute_par_id_rejete_si_employe_hors_mission(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    journee_id = c.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    alice_id = c.post("/employes", json={"nom": "Alice"}).json()["id"]
    intrus_id = c.post("/employes", json={"nom": "Intrus"}).json()["id"]
    mission_id = c.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [alice_id]},
    ).json()["id"]
    trajet_id = c.post("/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}).json()["id"]
    camion_id = _creer_camion(c)

    reponse = c.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "execute_par_id": intrus_id,
        },
    )
    assert reponse.status_code == 422


def test_execute_par_id_accepte_si_employe_de_la_mission(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    journee_id = c.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    alice_id = c.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = c.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [alice_id]},
    ).json()["id"]
    trajet_id = c.post("/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}).json()["id"]
    camion_id = _creer_camion(c)

    reponse = c.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "execute_par_id": alice_id,
            "debute_le": "2026-09-01T08:00:00Z",
            "termine_le": "2026-09-01T08:15:00Z",
        },
    )
    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["execute_par_id"] == alice_id
    assert corps["debute_le"] is not None
    assert corps["termine_le"] is not None


def test_ajuster_statut_relation_independamment_du_reste_de_la_fiche(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    client_id = c.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    assert c.get(f"/clients/{client_id}").json()["statut_relation"] is None

    reponse = c.patch(f"/clients/{client_id}/statut-relation", json={"statut_relation": "a_risque"})
    assert reponse.status_code == 200
    assert reponse.json()["statut_relation"] == "a_risque"

    # Un `PUT` complet sur le reste de la fiche ne doit pas écraser `statut_relation`.
    c.put(f"/clients/{client_id}", json={"nom": "Hughes Logistique"})
    assert c.get(f"/clients/{client_id}").json()["statut_relation"] == "a_risque"


def test_statut_relation_invalide_est_rejete(en_tant_que_responsable: TestClient) -> None:
    client_id = en_tant_que_responsable.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    reponse = en_tant_que_responsable.patch(
        f"/clients/{client_id}/statut-relation", json={"statut_relation": "invalide"}
    )
    assert reponse.status_code == 422


def test_employe_ne_peut_pas_ajuster_le_statut_relation(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    client_id = en_tant_que_responsable.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    reponse = en_tant_qu_employe.patch(
        f"/clients/{client_id}/statut-relation", json={"statut_relation": "bonne"}
    )
    assert reponse.status_code == 403


def test_observation_client_peut_etre_attribuee_a_un_employe(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    client_id = c.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    alice_id = c.post("/employes", json={"nom": "Alice"}).json()["id"]

    reponse = c.post(
        f"/clients/{client_id}/observations",
        json={
            "categorie": "comportement",
            "constate_le": "2026-09-01",
            "texte": "S'entend très bien avec Alice.",
            "employe_id": alice_id,
        },
    )
    assert reponse.status_code == 201
    assert reponse.json()["employe_id"] == alice_id


def test_observation_client_avec_employe_inexistant_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    client_id = en_tant_que_responsable.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    reponse = en_tant_que_responsable.post(
        f"/clients/{client_id}/observations",
        json={
            "categorie": "comportement",
            "constate_le": "2026-09-01",
            "texte": "Test.",
            "employe_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert reponse.status_code == 404
