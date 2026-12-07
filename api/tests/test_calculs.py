from __future__ import annotations

import uuid

from fastapi.testclient import TestClient


def _creer_camion(client: TestClient, **overrides: object) -> str:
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
    reponse = client.post("/camions", json=payload)
    assert reponse.status_code == 201, reponse.text
    return str(reponse.json()["id"])


def _creer_bloc(client: TestClient, **overrides: object) -> str:
    payload: dict[str, object] = {
        "identifiant": "BLOC-014",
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
    reponse = client.post("/blocs", json=payload)
    assert reponse.status_code == 201, reponse.text
    return str(reponse.json()["id"])


def test_calcul_reussi_de_bout_en_bout(en_tant_que_responsable: TestClient) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_1 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-2")

    reponse = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_1, bloc_2]}
    )
    assert reponse.status_code == 201, reponse.text
    corps = reponse.json()
    assert corps["statut"] == "succes"
    plans = corps["resultat"]["plans"]
    assert camion_id in plans
    assert set(plans[camion_id]["positions"]) == {bloc_1, bloc_2}
    assert len(plans[camion_id]["ordre_chargement"]) == 2
    assert set(plans[camion_id]["couleurs"]) == {bloc_1, bloc_2}

    calcul_id = corps["id"]
    relecture = en_tant_que_responsable.get(f"/calculs/{calcul_id}")
    assert relecture.status_code == 200
    assert relecture.json()["id"] == calcul_id


def test_calcul_avec_essieux_depasses_reste_un_succes_avec_avertissement(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir phase 9 : la charge par essieu n'est jamais une contrainte bloquante — un
    dépassement produit un avertissement informatif, jamais un `statut: "echec"`.
    """
    camion_id = _creer_camion(
        en_tant_que_responsable,
        essieux=[
            {"position_cm": 0.0, "charge_max_kg": 500.0},
            {"position_cm": 1000.0, "charge_max_kg": 500.0},
        ],
    )
    bloc_id = _creer_bloc(en_tant_que_responsable, poids_kg=900.0)

    reponse = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    )
    assert reponse.status_code == 201, reponse.text
    corps = reponse.json()
    assert corps["statut"] == "succes"
    avertissements = corps["resultat"]["plans"][camion_id]["avertissements"]
    assert len(avertissements) == 1
    assert "essieu" in avertissements[0].lower()


def test_calcul_utilise_la_marge_personnalisee_de_l_utilisateur(
    en_tant_que_responsable: TestClient,
) -> None:
    # Ajustement exact (0 cm de jeu) : infaisable avec la marge par défaut du moteur (2 cm),
    # mais l'utilisateur a personnalisé sa marge à 0 sans le préciser dans la requête.
    camion_id = _creer_camion(
        en_tant_que_responsable, longueur_int_cm=100.0, largeur_int_cm=100.0, hauteur_int_cm=100.0
    )
    bloc_id = _creer_bloc(en_tant_que_responsable, orientation_autorisee=False)

    sans_preference = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    )
    assert sans_preference.json()["statut"] == "echec"

    en_tant_que_responsable.put(
        "/auth/moi/preferences", json={"marge_cm": 0.0, "marge_volume_ratio": 1.0}
    )
    avec_preference = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    )
    assert avec_preference.json()["statut"] == "succes"


def test_calcul_infaisable_remonte_des_alertes(en_tant_que_responsable: TestClient) -> None:
    camion_id = _creer_camion(
        en_tant_que_responsable, longueur_int_cm=50.0, largeur_int_cm=50.0, hauteur_int_cm=50.0
    )
    bloc_id = _creer_bloc(en_tant_que_responsable, orientation_autorisee=False)

    reponse = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    )
    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["statut"] == "echec"
    assert len(corps["resultat"]["alertes_affectation"]) > 0


def test_calcul_avec_camion_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    bloc_id = _creer_bloc(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/calculs",
        json={"camion_ids": [str(uuid.uuid4())], "bloc_ids": [bloc_id]},
    )
    assert reponse.status_code == 404


def test_calcul_avec_bloc_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/calculs",
        json={"camion_ids": [camion_id], "bloc_ids": [str(uuid.uuid4())]},
    )
    assert reponse.status_code == 404


def test_lire_calcul_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get(f"/calculs/{uuid.uuid4()}")
    assert reponse.status_code == 404


def test_lister_les_calculs(en_tant_que_responsable: TestClient) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)
    en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    )
    reponse = en_tant_que_responsable.get("/calculs")
    assert reponse.status_code == 200
    assert len(reponse.json()) == 1


def test_vue_svg_apres_suppression_du_camion_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)
    calcul_id = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    ).json()["id"]

    assert en_tant_que_responsable.delete(f"/camions/{camion_id}").status_code == 204

    dessus = en_tant_que_responsable.get(f"/calculs/{calcul_id}/camions/{camion_id}/vue-dessus.svg")
    assert dessus.status_code == 404
    arriere = en_tant_que_responsable.get(
        f"/calculs/{calcul_id}/camions/{camion_id}/vue-arriere.svg"
    )
    assert arriere.status_code == 404


def test_employe_ne_peut_pas_lancer_de_calcul_mais_peut_le_consulter(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)
    calcul_id = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    ).json()["id"]

    assert (
        en_tant_qu_employe.post(
            "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
        ).status_code
        == 403
    )
    assert en_tant_qu_employe.get(f"/calculs/{calcul_id}").status_code == 200


def test_vues_svg_du_plan(en_tant_que_responsable: TestClient) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)
    calcul_id = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    ).json()["id"]

    dessus = en_tant_que_responsable.get(f"/calculs/{calcul_id}/camions/{camion_id}/vue-dessus.svg")
    assert dessus.status_code == 200
    assert dessus.headers["content-type"] == "image/svg+xml"
    assert "<svg" in dessus.text
    assert bloc_id in dessus.text

    arriere = en_tant_que_responsable.get(
        f"/calculs/{calcul_id}/camions/{camion_id}/vue-arriere.svg"
    )
    assert arriere.status_code == 200
    assert "<svg" in arriere.text


def test_vue_svg_camion_absent_du_plan_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)
    calcul_id = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    ).json()["id"]

    autre_camion_id = _creer_camion(en_tant_que_responsable, nom="CAMION-2")
    reponse = en_tant_que_responsable.get(
        f"/calculs/{calcul_id}/camions/{autre_camion_id}/vue-dessus.svg"
    )
    assert reponse.status_code == 404


def _construire_mission_avec_taches(
    client: TestClient, camion_id: str, bloc_1: str, bloc_2: str
) -> tuple[str, str]:
    """Construit journée → mission → trajet → (chargement, dépôt à un arrêt avec deux blocs,
    déchargement), et renvoie `(mission_id, libelle_arret)`.
    """
    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée matin", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id = client.post("/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}).json()[
        "id"
    ]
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
    return mission_id, "Client Lyon"


def test_calcul_via_mission_derive_flotte_blocs_et_ordre(
    en_tant_que_responsable: TestClient,
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_1 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-2")
    mission_id, libelle_arret = _construire_mission_avec_taches(
        en_tant_que_responsable, camion_id, bloc_1, bloc_2
    )

    via_mission = en_tant_que_responsable.post("/calculs", json={"mission_id": mission_id})
    assert via_mission.status_code == 201, via_mission.text
    corps_mission = via_mission.json()
    assert corps_mission["mission_id"] == mission_id
    assert sorted(corps_mission["camion_ids"]) == sorted([camion_id])
    assert sorted(corps_mission["bloc_ids"]) == sorted([bloc_1, bloc_2])

    ad_hoc = en_tant_que_responsable.post(
        "/calculs",
        json={
            "camion_ids": [camion_id],
            "bloc_ids": [bloc_1, bloc_2],
            "ordre_destinations": [libelle_arret],
        },
    )
    assert ad_hoc.status_code == 201, ad_hoc.text

    # Non-régression du moteur : même flotte/blocs/ordre dérivés ou fournis à la main -> même
    # affectation et même plan faisable. Ne compare pas `resultat` positions au bit près : avec
    # un centre de gravité réel (voir phase 9), une cible non atteignable exactement en
    # coordonnées entières peut admettre plusieurs arrangements également optimaux — le
    # solveur peut légitimement en choisir un différent selon l'ordre dans lequel les blocs
    # lui sont soumis (identique en valeur, pas forcément en ordre, entre dérivation et saisie
    # ad hoc), sans que ce soit une régression.
    resultat_mission = corps_mission["resultat"]
    resultat_ad_hoc = ad_hoc.json()["resultat"]
    assert corps_mission["statut"] == ad_hoc.json()["statut"] == "succes"
    assert resultat_mission["camions_utilises"] == resultat_ad_hoc["camions_utilises"]
    plan_mission = resultat_mission["plans"][camion_id]
    plan_ad_hoc = resultat_ad_hoc["plans"][camion_id]
    assert plan_mission["faisable"] is plan_ad_hoc["faisable"] is True
    assert set(plan_mission["positions"]) == set(plan_ad_hoc["positions"]) == {bloc_1, bloc_2}


def test_calcul_mission_avec_ordre_destinations_explicite(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir phase 11 : un `ordre_destinations` fourni explicitement par l'appelant reste
    respecté tel quel même pour un calcul dérivé d'une mission (désactive `sequence_retrait`
    pour ne pas le court-circuiter silencieusement).
    """
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_1 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-2")
    mission_id, libelle_arret = _construire_mission_avec_taches(
        en_tant_que_responsable, camion_id, bloc_1, bloc_2
    )

    reponse = en_tant_que_responsable.post(
        "/calculs", json={"mission_id": mission_id, "ordre_destinations": [libelle_arret]}
    )

    assert reponse.status_code == 201, reponse.text
    assert reponse.json()["statut"] == "succes"


def test_calcul_mission_expose_etapes_et_explications(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir phase 11 : le rejeu arrêt par arrêt et l'explication du placement sont exposés
    dans le résultat pour un calcul dérivé d'une mission.
    """
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_1 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-2")
    mission_id, libelle_arret = _construire_mission_avec_taches(
        en_tant_que_responsable, camion_id, bloc_1, bloc_2
    )

    reponse = en_tant_que_responsable.post("/calculs", json={"mission_id": mission_id})
    assert reponse.status_code == 201, reponse.text
    plan = reponse.json()["resultat"]["plans"][camion_id]

    etapes = plan["etapes"]
    # "Départ" reflète toujours l'état initial (voir phase 11) ; ici les deux blocs sont déjà
    # référencés par la tâche de dépôt (première apparition non-récupération), donc "à bord"
    # dès le départ. "Chargement" (tâche sans bloc_ids explicites) ne change rien à cet état.
    assert [e["libelle"] for e in etapes] == [
        "Départ",
        "Chargement",
        libelle_arret,
        "Déchargement",
    ]
    assert sorted(etapes[0]["blocs_a_bord"]) == sorted([bloc_1, bloc_2])
    assert sorted(etapes[1]["blocs_a_bord"]) == sorted([bloc_1, bloc_2])
    assert etapes[2]["blocs_a_bord"] == []
    assert etapes[3]["blocs_a_bord"] == []

    assert set(plan["explications"]) == {bloc_1, bloc_2}


def test_calcul_ad_hoc_etapes_est_vide(en_tant_que_responsable: TestClient) -> None:
    """Voir phase 11 : un calcul ad hoc (sans mission) n'a pas d'arrêts à rejouer."""
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)

    reponse = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    )

    assert reponse.json()["resultat"]["plans"][camion_id]["etapes"] == []


def test_vue_svg_avec_etape_filtre_les_blocs(en_tant_que_responsable: TestClient) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_1 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-2")
    mission_id, _ = _construire_mission_avec_taches(
        en_tant_que_responsable, camion_id, bloc_1, bloc_2
    )
    calcul_id = en_tant_que_responsable.post(
        "/calculs", json={"mission_id": mission_id}
    ).json()["id"]

    au_depart = en_tant_que_responsable.get(
        f"/calculs/{calcul_id}/camions/{camion_id}/vue-dessus.svg", params={"etape": 0}
    )
    assert au_depart.status_code == 200
    assert bloc_1 in au_depart.text
    assert bloc_2 in au_depart.text

    apres_depot = en_tant_que_responsable.get(
        f"/calculs/{calcul_id}/camions/{camion_id}/vue-dessus.svg", params={"etape": 2}
    )
    assert apres_depot.status_code == 200
    assert bloc_1 not in apres_depot.text
    assert bloc_2 not in apres_depot.text

    arriere = en_tant_que_responsable.get(
        f"/calculs/{calcul_id}/camions/{camion_id}/vue-arriere.svg", params={"etape": 0}
    )
    assert arriere.status_code == 200
    assert bloc_1 in arriere.text


def test_vue_svg_avec_etape_hors_limites_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_1 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-2")
    mission_id, _ = _construire_mission_avec_taches(
        en_tant_que_responsable, camion_id, bloc_1, bloc_2
    )
    calcul_id = en_tant_que_responsable.post(
        "/calculs", json={"mission_id": mission_id}
    ).json()["id"]

    trop_grande = en_tant_que_responsable.get(
        f"/calculs/{calcul_id}/camions/{camion_id}/vue-dessus.svg", params={"etape": 99}
    )
    assert trop_grande.status_code == 404

    negative = en_tant_que_responsable.get(
        f"/calculs/{calcul_id}/camions/{camion_id}/vue-dessus.svg", params={"etape": -1}
    )
    assert negative.status_code == 404


def test_etapes_avec_depot_et_recuperation_au_meme_arret(
    en_tant_que_responsable: TestClient,
) -> None:
    """Un même arrêt peut porter à la fois un dépôt et une récupération (voir
    [phase 6](../docs/phase/phase-6-missions-trajets.md)) — les deux effets doivent se
    combiner en une seule étape de rejeu (voir phase 11), pas deux étapes séparées.
    """
    client = en_tant_que_responsable
    camion_id = _creer_camion(client)
    bloc_depose = _creer_bloc(client, identifiant="DEPOSE")
    bloc_recupere = _creer_bloc(client, identifiant="RECUPERE")

    journee_id = client.post("/journees", json={"date": "2026-09-03"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={
            "nom": "Tournée dépôt+récupération",
            "journee_id": journee_id,
            "employe_ids": [employe_id],
        },
    ).json()["id"]
    trajet_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet unique"}
    ).json()["id"]
    arret_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]

    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": 0,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_depose],
        },
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "recuperation",
            "rang": 1,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_recupere],
        },
    )

    reponse = client.post("/calculs", json={"mission_id": mission_id})
    assert reponse.status_code == 201, reponse.text
    plan = reponse.json()["resultat"]["plans"][camion_id]

    # Une seule étape pour l'arrêt (dépôt et récupération regroupés), pas deux.
    etapes_arret = [e for e in plan["etapes"] if e["libelle"] == "Client Lyon"]
    assert len(etapes_arret) == 1
    assert etapes_arret[0]["blocs_a_bord"] == [bloc_recupere]


def test_calcul_via_mission_a_deux_trajets_derive_un_ordre_a_deux_arrets(
    en_tant_que_responsable: TestClient,
) -> None:
    """Généralisation multi-arrêts (voir phase 9) : `_deriver_depuis_mission` ne suppose pas
    un dépôt unique — deux trajets à un arrêt chacun produisent un `ordre_destinations` à deux
    entrées, dans l'ordre des trajets puis des rangs.
    """
    client = en_tant_que_responsable
    # Largeur juste insuffisante (avec la marge de sécurité par défaut) pour deux blocs de
    # 100cm côte à côte : force un rangement en file simple le long de la longueur, rendant
    # l'ordre de déchargement observable sans ambiguïté de position (même précaution que les
    # tests analogues d'`engine/tests/test_placement.py`).
    camion_id = _creer_camion(client, largeur_int_cm=200.0, largeur_porte_cm=200.0)
    bloc_1 = _creer_bloc(client, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(client, identifiant="BLOC-2")

    journee_id = client.post("/journees", json={"date": "2026-09-02"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={
            "nom": "Tournée multi-arrêts",
            "journee_id": journee_id,
            "employe_ids": [employe_id],
        },
    ).json()["id"]

    trajet_a = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    arret_a = client.post(
        "/arrets", json={"trajet_id": trajet_a, "libelle": "Client A", "rang": 0}
    ).json()["id"]
    client.post(
        "/taches",
        json={"trajet_id": trajet_a, "type_tache": "chargement", "rang": 0, "camion_id": camion_id},
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_a,
            "type_tache": "depot",
            "rang": 1,
            "camion_id": camion_id,
            "arret_id": arret_a,
            "bloc_ids": [bloc_1],
        },
    )

    trajet_b = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet B"}
    ).json()["id"]
    arret_b = client.post(
        "/arrets", json={"trajet_id": trajet_b, "libelle": "Client B", "rang": 0}
    ).json()["id"]
    client.post(
        "/taches",
        json={"trajet_id": trajet_b, "type_tache": "chargement", "rang": 0, "camion_id": camion_id},
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_b,
            "type_tache": "depot",
            "rang": 1,
            "camion_id": camion_id,
            "arret_id": arret_b,
            "bloc_ids": [bloc_2],
        },
    )

    reponse = client.post("/calculs", json={"mission_id": mission_id})
    assert reponse.status_code == 201, reponse.text
    corps = reponse.json()
    assert sorted(corps["bloc_ids"]) == sorted([bloc_1, bloc_2])
    plan = corps["resultat"]["plans"][camion_id]
    # Bloc de "Client B" (dernier arrêt) chargé en premier — donc plus profond dans le camion
    # — que celui de "Client A" (premier arrêt), confirmant que l'ordre à deux entrées dérivé
    # de la mission est bien pris en compte par le moteur, pas seulement transmis.
    assert plan["ordre_chargement"].index(bloc_2) < plan["ordre_chargement"].index(bloc_1)


def test_calcul_mission_avec_camion_ids_explicite_gagne(
    en_tant_que_responsable: TestClient,
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    autre_camion_id = _creer_camion(en_tant_que_responsable, nom="CAMION-2")
    bloc_1 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-2")
    mission_id, _ = _construire_mission_avec_taches(
        en_tant_que_responsable, camion_id, bloc_1, bloc_2
    )

    reponse = en_tant_que_responsable.post(
        "/calculs",
        json={
            "mission_id": mission_id,
            "camion_ids": [autre_camion_id],
            "bloc_ids": [bloc_1, bloc_2],
        },
    )
    assert reponse.status_code == 201, reponse.text
    assert reponse.json()["camion_ids"] == [autre_camion_id]


def test_calcul_sans_mission_ni_listes_renvoie_422(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/calculs", json={})
    assert reponse.status_code == 422


def test_calcul_mission_inexistante_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/calculs", json={"mission_id": str(uuid.uuid4())})
    assert reponse.status_code == 404


def test_calcul_mission_sans_bloc_rattache_renvoie_422(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = en_tant_que_responsable.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = en_tant_que_responsable.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = en_tant_que_responsable.post(
        "/missions",
        json={"nom": "Tournée matin", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]

    reponse = en_tant_que_responsable.post("/calculs", json={"mission_id": mission_id})
    assert reponse.status_code == 422


def test_calcul_ad_hoc_avec_bloc_a_la_corbeille_renvoie_409(
    en_tant_que_responsable: TestClient,
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)
    en_tant_que_responsable.delete(f"/blocs/{bloc_id}")

    reponse = en_tant_que_responsable.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    )
    assert reponse.status_code == 409


def test_calcul_mission_exclut_un_bloc_mis_a_la_corbeille(
    en_tant_que_responsable: TestClient,
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_1 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-2")
    mission_id, _ = _construire_mission_avec_taches(
        en_tant_que_responsable, camion_id, bloc_1, bloc_2
    )
    en_tant_que_responsable.delete(f"/blocs/{bloc_2}")

    reponse = en_tant_que_responsable.post("/calculs", json={"mission_id": mission_id})
    assert reponse.status_code == 201, reponse.text
    assert reponse.json()["bloc_ids"] == [bloc_1]
