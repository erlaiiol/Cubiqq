from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import Mission


def _creer_journee(client: TestClient, date: str = "2026-09-01") -> str:
    reponse: str = client.post("/journees", json={"date": date}).json()["id"]
    return reponse


def _creer_employe(client: TestClient, nom: str = "Alice") -> str:
    reponse: str = client.post("/employes", json={"nom": nom}).json()["id"]
    return reponse


def _mission_payload(
    journee_id: str, employe_ids: list[str], **overrides: object
) -> dict[str, object]:
    payload: dict[str, object] = {
        "nom": "Tournée matin",
        "journee_id": journee_id,
        "employe_ids": employe_ids,
    }
    payload.update(overrides)
    return payload


def test_responsable_peut_creer_une_mission(en_tant_que_responsable: TestClient) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    )
    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["nom"] == "Tournée matin"
    assert corps["employe_ids"] == [employe_id]
    assert corps["statut"] == "planifiee"


def test_employe_ne_peut_pas_creer_une_mission(en_tant_qu_employe: TestClient) -> None:
    reponse = en_tant_qu_employe.post(
        "/missions",
        json=_mission_payload("00000000-0000-0000-0000-000000000000", []),
    )
    assert reponse.status_code == 403


def test_creer_mission_avec_journee_inexistante_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = _creer_employe(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/missions",
        json=_mission_payload("00000000-0000-0000-0000-000000000000", [employe_id]),
    )
    assert reponse.status_code == 404


def test_creer_mission_avec_employe_inexistant_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/missions",
        json=_mission_payload(journee_id, ["00000000-0000-0000-0000-000000000000"]),
    )
    assert reponse.status_code == 404


def test_modifier_une_mission_ne_touche_pas_le_statut(en_tant_que_responsable: TestClient) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]

    autre_employe_id = _creer_employe(en_tant_que_responsable, nom="Bob")
    reponse = en_tant_que_responsable.put(
        f"/missions/{mission_id}",
        json=_mission_payload(journee_id, [autre_employe_id], nom="Tournée renommée"),
    )
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["nom"] == "Tournée renommée"
    assert corps["employe_ids"] == [autre_employe_id]
    assert corps["statut"] == "planifiee"


def test_demarrer_puis_cloturer_une_mission(en_tant_que_responsable: TestClient) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]

    reponse = en_tant_que_responsable.post(f"/missions/{mission_id}/demarrer")
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "en_cours"

    reponse = en_tant_que_responsable.post(f"/missions/{mission_id}/cloturer")
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "terminee"


def test_demarrer_une_mission_deja_en_cours_est_rejete(en_tant_que_responsable: TestClient) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]
    en_tant_que_responsable.post(f"/missions/{mission_id}/demarrer")

    reponse = en_tant_que_responsable.post(f"/missions/{mission_id}/demarrer")
    assert reponse.status_code == 409


def test_cloturer_une_mission_planifiee_est_rejete(en_tant_que_responsable: TestClient) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]

    reponse = en_tant_que_responsable.post(f"/missions/{mission_id}/cloturer")
    assert reponse.status_code == 409


def test_modifier_le_contenu_reste_possible_mission_en_cours(
    en_tant_que_responsable: TestClient,
) -> None:
    """Décision actée : aucun verrou sur le contenu d'une mission, y compris en cours — un
    employé doit pouvoir corriger le contenu en cours de route (voir
    docs/phase/phase-6-missions-trajets.md).
    """
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]
    en_tant_que_responsable.post(f"/missions/{mission_id}/demarrer")

    reponse = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet ajouté en cours de mission"}
    )
    assert reponse.status_code == 201


def test_mettre_a_la_corbeille_une_mission_cache_ses_trajets(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]

    en_tant_que_responsable.delete(f"/missions/{mission_id}")

    assert en_tant_que_responsable.get("/trajets").json() == []
    trajet_restant = en_tant_que_responsable.get(f"/trajets/{trajet_id}").json()
    assert trajet_restant["supprime_le"] is not None


def test_creer_trajet_sous_mission_a_la_corbeille_est_refuse(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]
    en_tant_que_responsable.delete(f"/missions/{mission_id}")

    reponse = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    )
    assert reponse.status_code == 409


def test_restaurer_une_mission_ne_ressuscite_pas_un_trajet_supprime_independamment(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir phase 12 : même garde-fou que pour Journée → Mission, un niveau plus bas."""
    client = en_tant_que_responsable
    journee_id = _creer_journee(client)
    employe_id = _creer_employe(client)
    mission_id = client.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]
    trajet_a_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    trajet_b_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet B"}
    ).json()["id"]

    assert client.delete(f"/trajets/{trajet_a_id}").status_code == 200

    assert client.delete(f"/missions/{mission_id}").status_code == 200
    assert client.post(f"/missions/{mission_id}/restaurer").status_code == 200

    trajet_a = client.get(f"/trajets/{trajet_a_id}").json()
    trajet_b = client.get(f"/trajets/{trajet_b_id}").json()
    assert trajet_a["supprime_le"] is not None
    assert trajet_b["supprime_le"] is None


def test_mettre_a_la_corbeille_et_restaurer_une_mission(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    en_tant_que_responsable.delete(f"/missions/{mission_id}")

    reponse = en_tant_que_responsable.post(f"/missions/{mission_id}/restaurer")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is None
    assert len(en_tant_que_responsable.get("/missions").json()) == 1
    trajet_restaure = en_tant_que_responsable.get(f"/trajets/{trajet_id}").json()
    assert trajet_restaure["supprime_le"] is None


def test_restaurer_une_mission_pas_a_la_corbeille_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]
    reponse = en_tant_que_responsable.post(f"/missions/{mission_id}/restaurer")
    assert reponse.status_code == 404


def test_restaurer_une_mission_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    journee_id = _creer_journee(en_tant_que_responsable)
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = en_tant_que_responsable.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]
    en_tant_que_responsable.delete(f"/missions/{mission_id}")

    mission = db_session.get(Mission, mission_id)
    assert mission is not None
    mission.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/missions/{mission_id}/restaurer")
    assert reponse.status_code == 410


# --- Cycle de vie des blocs (voir docs/phase/phase-7-cycle-vie-blocs.md) --------------------


def _creer_camion(client: TestClient, nom: str = "CAMION-1") -> str:
    reponse: str = client.post(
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
    ).json()["id"]
    return reponse


def _creer_bloc(client: TestClient, identifiant: str = "BLOC-1", **overrides: object) -> str:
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


def _construire_mission_prete_a_demarrer(
    client: TestClient,
) -> tuple[str, str, str, str, str, str]:
    """Journée → mission → trajet → (chargement, dépôt d'un bloc, récupération d'un autre,
    déchargement) — renvoie `(mission_id, trajet_id, camion_id, arret_id, bloc_depose_id,
    bloc_recupere_id)`.
    """
    journee_id = _creer_journee(client)
    employe_id = _creer_employe(client)
    mission_id = client.post("/missions", json=_mission_payload(journee_id, [employe_id])).json()[
        "id"
    ]
    trajet_id = client.post("/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}).json()[
        "id"
    ]
    camion_id = _creer_camion(client)
    arret_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    bloc_depose_id = _creer_bloc(client, "BLOC-DEPOSE")
    bloc_recupere_id = _creer_bloc(client, "BLOC-RECUPERE")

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
            "bloc_ids": [bloc_depose_id],
        },
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "recuperation",
            "rang": 2,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_recupere_id],
        },
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "dechargement",
            "rang": 3,
            "camion_id": camion_id,
        },
    )
    return mission_id, trajet_id, camion_id, arret_id, bloc_depose_id, bloc_recupere_id


def test_demarrer_mission_passe_les_blocs_concernes_en_mission(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id, _, _, _, bloc_depose_id, bloc_recupere_id = _construire_mission_prete_a_demarrer(
        en_tant_que_responsable
    )

    en_tant_que_responsable.post(f"/missions/{mission_id}/demarrer")

    assert en_tant_que_responsable.get(f"/blocs/{bloc_depose_id}").json()["statut"] == "en_mission"
    assert (
        en_tant_que_responsable.get(f"/blocs/{bloc_recupere_id}").json()["statut"] == "en_mission"
    )


def test_cloturer_mission_ignore_un_bloc_deja_a_la_corbeille(
    en_tant_que_responsable: TestClient,
) -> None:
    """Un bloc référencé par une tâche mais déjà mis à la corbeille entre-temps (par une action
    indépendante) ne doit pas faire échouer la clôture — il est simplement ignoré (voir
    `api/mission_taches.py::blocs_par_type_tache_de_la_mission`).
    """
    mission_id, _, _, _, bloc_depose_id, bloc_recupere_id = _construire_mission_prete_a_demarrer(
        en_tant_que_responsable
    )
    en_tant_que_responsable.post(f"/missions/{mission_id}/demarrer")
    en_tant_que_responsable.delete(f"/blocs/{bloc_recupere_id}")

    reponse = en_tant_que_responsable.post(f"/missions/{mission_id}/cloturer")
    assert reponse.status_code == 200
    assert en_tant_que_responsable.get(f"/blocs/{bloc_depose_id}").json()["statut"] == "depose"
    # Le bloc à la corbeille reste dans la corbeille, sans erreur ni statut mis à jour.
    assert len(en_tant_que_responsable.get("/blocs?corbeille=true").json()) == 1


def test_cloturer_mission_repartit_depose_et_a_la_maison(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id, _, _, _, bloc_depose_id, bloc_recupere_id = _construire_mission_prete_a_demarrer(
        en_tant_que_responsable
    )
    en_tant_que_responsable.post(f"/missions/{mission_id}/demarrer")

    en_tant_que_responsable.post(f"/missions/{mission_id}/cloturer")

    # Référencé par une tâche de dépôt -> état terminal "déposé".
    assert en_tant_que_responsable.get(f"/blocs/{bloc_depose_id}").json()["statut"] == "depose"
    # Référencé seulement par récupération (jamais dépôt) -> rentre à la maison.
    assert (
        en_tant_que_responsable.get(f"/blocs/{bloc_recupere_id}").json()["statut"] == "a_la_maison"
    )


def test_purger_blocs_estimes_endpoint_n_existe_plus(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir la correction dans docs/phase/phase-7-cycle-vie-blocs.md : la distinction "bloc
    estimé" reposait sur un malentendu — un bloc est un bloc, il se supprime via la corbeille
    standard (déjà en place), pas via un mécanisme de purge dédié.
    """
    mission_id, _, _, _, _, _ = _construire_mission_prete_a_demarrer(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/purger-blocs-estimes", json={"bloc_ids": [str(mission_id)]}
    )
    assert reponse.status_code == 404


def _creer_produit(client: TestClient, **overrides: object) -> str:
    payload: dict[str, object] = {
        "nom": "Verre romain",
        "poids_unitaire_kg": 0.2,
        "longueur_cm": 8.0,
        "largeur_cm": 8.0,
        "hauteur_cm": 12.0,
        "stock_total": 100,
        "prix_achat_unitaire_eur": 1.5,
        "prix_vente_unitaire_eur": 2.5,
    }
    payload.update(overrides)
    reponse: str = client.post("/produits", json=payload).json()["id"]
    return reponse


def _construire_mission_avec_composition(
    client: TestClient, produit_id: str, quantite_deposee: int, quantite_recuperee: int
) -> str:
    """Même scénario que `_construire_mission_prete_a_demarrer` (chargement, dépôt, récupération,
    déchargement), mais avec des blocs composés du produit donné — pour vérifier l'ajustement de
    stock à la clôture (voir docs/phase/phase-18-disponibilite-stock-produit.md)."""
    journee_id = _creer_journee(client)
    employe_id = _creer_employe(client)
    mission_id: str = client.post(
        "/missions", json=_mission_payload(journee_id, [employe_id])
    ).json()["id"]
    trajet_id = client.post("/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}).json()[
        "id"
    ]
    camion_id = _creer_camion(client)
    arret_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    # `LigneCompositionBloc.quantite` exige `> 0` — une composition vide plutôt qu'une ligne à
    # quantité nulle quand un scénario de test n'a besoin que d'un seul mouvement.
    bloc_depose_id = _creer_bloc(
        client,
        "BLOC-DEPOSE",
        composition=[{"produit_id": produit_id, "quantite": quantite_deposee}]
        if quantite_deposee > 0
        else [],
    )
    bloc_recupere_id = _creer_bloc(
        client,
        "BLOC-RECUPERE",
        composition=[{"produit_id": produit_id, "quantite": quantite_recuperee}]
        if quantite_recuperee > 0
        else [],
    )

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
            "bloc_ids": [bloc_depose_id],
        },
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "recuperation",
            "rang": 2,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_recupere_id],
        },
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "dechargement",
            "rang": 3,
            "camion_id": camion_id,
        },
    )
    return mission_id


def test_cloturer_mission_ajuste_le_stock_des_produits(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(en_tant_que_responsable, stock_total=100)
    mission_id = _construire_mission_avec_composition(
        en_tant_que_responsable, produit_id, quantite_deposee=30, quantite_recuperee=10
    )

    en_tant_que_responsable.post(f"/missions/{mission_id}/demarrer")
    en_tant_que_responsable.post(f"/missions/{mission_id}/cloturer")

    # 100 - 30 (déposé chez le client) + 10 (rapporté à la maison) = 80.
    produit = en_tant_que_responsable.get(f"/produits/{produit_id}").json()
    assert produit["stock_total"] == 80


def test_cloturer_mission_ne_rend_jamais_le_stock_negatif(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(en_tant_que_responsable, stock_total=5)
    mission_id = _construire_mission_avec_composition(
        en_tant_que_responsable, produit_id, quantite_deposee=30, quantite_recuperee=0
    )

    en_tant_que_responsable.post(f"/missions/{mission_id}/demarrer")
    reponse = en_tant_que_responsable.post(f"/missions/{mission_id}/cloturer")

    assert reponse.status_code == 200
    produit = en_tant_que_responsable.get(f"/produits/{produit_id}").json()
    assert produit["stock_total"] == 0
