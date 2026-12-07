"""Voir [phase 40](../../docs/phase/phase-40-declaration-perte-produit.md) — déclaration de
perte produit terrain, validée/rejetée par un manager avant tout effet stock/marge.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _creer_trajet(client: TestClient) -> tuple[str, str]:
    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id: str = client.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id: str = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    return mission_id, trajet_id


def _creer_camion(client: TestClient, nom: str = "CAMION-PERTE") -> str:
    camion_id: str = client.post(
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
    return camion_id


def _creer_arret(client: TestClient, trajet_id: str, rang: int = 0) -> str:
    arret_id: str = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": rang}
    ).json()["id"]
    return arret_id


def _creer_produit(client: TestClient, **overrides: object) -> str:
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
    result: str = client.post("/produits", json=payload).json()["id"]
    return result


def _creer_bloc(client: TestClient, produit_id: str, quantite: int, identifiant: str) -> str:
    bloc_id: str = client.post(
        "/blocs",
        json={
            "identifiant": identifiant,
            "type_mobilite": "palette",
            "longueur_cm": 120.0,
            "largeur_cm": 80.0,
            "hauteur_cm": 100.0,
            "poids_kg": 82.0,
            "destination": "Lyon",
            "orientation_autorisee": True,
            "empilable": False,
            "fixation_contenu": "sangle",
            "composition": [{"produit_id": produit_id, "quantite": quantite}],
        },
    ).json()["id"]
    return bloc_id


def _creer_tache(
    client: TestClient,
    trajet_id: str,
    camion_id: str,
    arret_id: str,
    bloc_ids: list[str],
    type_tache: str = "depot",
    rang: int = 1,
) -> str:
    tache_id: str = client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": type_tache,
            "rang": rang,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": bloc_ids,
        },
    ).json()["id"]
    return tache_id


def _preparer_tache_de_depot(
    client: TestClient, quantite_produit: int = 200
) -> tuple[str, str, str]:
    """Retourne `(trajet_id, tache_id, produit_id)` — une tâche de dépôt active avec un bloc
    dont la composition contient un produit."""
    _, trajet_id = _creer_trajet(client)
    camion_id = _creer_camion(client)
    arret_id = _creer_arret(client, trajet_id)
    produit_id = _creer_produit(client, stock_total=quantite_produit)
    bloc_id = _creer_bloc(client, produit_id, 10, "BLOC-PERTE")
    tache_id = _creer_tache(client, trajet_id, camion_id, arret_id, [bloc_id])
    return trajet_id, tache_id, produit_id


def _payload_declaration(
    tache_id: str, produit_id: str, quantite_perdue: int = 3
) -> dict[str, object]:
    return {
        "tache_id": tache_id,
        "lignes": [{"produit_id": produit_id, "quantite_perdue": quantite_perdue}],
    }


def test_employe_peut_declarer_une_perte_sur_une_tache_de_depot(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    _, tache_id, produit_id = _preparer_tache_de_depot(en_tant_que_responsable)

    reponse = en_tant_qu_employe.post(
        "/declarations-perte", json=_payload_declaration(tache_id, produit_id)
    )

    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["statut"] == "declaree"
    assert corps["tache_id"] == tache_id
    assert corps["lignes"][0]["produit_id"] == produit_id
    assert corps["lignes"][0]["quantite_perdue"] == 3
    assert corps["cout_total_eur"] is None


def test_declaration_seule_naffecte_ni_stock_ni_marge(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    trajet_id, tache_id, produit_id = _preparer_tache_de_depot(c)
    stock_avant = c.get(f"/produits/{produit_id}").json()["stock_total"]
    marge_avant = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]

    c.post("/declarations-perte", json=_payload_declaration(tache_id, produit_id))

    assert c.get(f"/produits/{produit_id}").json()["stock_total"] == stock_avant
    assert c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"] == marge_avant


def test_valider_decremente_le_stock_fige_le_cout_et_alimente_la_marge(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    trajet_id, tache_id, produit_id = _preparer_tache_de_depot(c)
    stock_avant = c.get(f"/produits/{produit_id}").json()["stock_total"]
    marge_avant = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]

    declaration_id = c.post(
        "/declarations-perte", json=_payload_declaration(tache_id, produit_id, quantite_perdue=3)
    ).json()["id"]

    reponse = c.post(f"/declarations-perte/{declaration_id}/valider")

    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["statut"] == "validee"
    assert corps["cout_total_eur"] == 3 * 1.5
    assert corps["lignes"][0]["prix_achat_unitaire_eur_au_moment"] == 1.5

    assert c.get(f"/produits/{produit_id}").json()["stock_total"] == stock_avant - 3
    marge_apres = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]
    assert marge_apres == marge_avant - 3 * 1.5


def test_valider_clampe_le_stock_a_zero(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    _, tache_id, produit_id = _preparer_tache_de_depot(c, quantite_produit=2)

    declaration_id = c.post(
        "/declarations-perte", json=_payload_declaration(tache_id, produit_id, quantite_perdue=5)
    ).json()["id"]
    c.post(f"/declarations-perte/{declaration_id}/valider")

    assert c.get(f"/produits/{produit_id}").json()["stock_total"] == 0


def test_rejeter_naffecte_ni_stock_ni_marge_et_reste_consultable(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    trajet_id, tache_id, produit_id = _preparer_tache_de_depot(c)
    stock_avant = c.get(f"/produits/{produit_id}").json()["stock_total"]
    marge_avant = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]

    declaration_id = c.post(
        "/declarations-perte", json=_payload_declaration(tache_id, produit_id)
    ).json()["id"]

    reponse = c.post(
        f"/declarations-perte/{declaration_id}/rejeter",
        json={"commentaire_rejet": "Erreur de saisie."},
    )
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["statut"] == "rejetee"
    assert corps["commentaire_rejet"] == "Erreur de saisie."

    assert c.get(f"/produits/{produit_id}").json()["stock_total"] == stock_avant
    assert c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"] == marge_avant
    assert c.get(f"/declarations-perte/{declaration_id}").status_code == 200


def test_employe_ne_peut_pas_valider_ni_rejeter(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    _, tache_id, produit_id = _preparer_tache_de_depot(en_tant_que_responsable)
    declaration_id = en_tant_qu_employe.post(
        "/declarations-perte", json=_payload_declaration(tache_id, produit_id)
    ).json()["id"]

    assert (
        en_tant_qu_employe.post(f"/declarations-perte/{declaration_id}/valider").status_code
        == 403
    )
    assert (
        en_tant_qu_employe.post(
            f"/declarations-perte/{declaration_id}/rejeter", json={}
        ).status_code
        == 403
    )


def test_valider_une_declaration_deja_validee_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    _, tache_id, produit_id = _preparer_tache_de_depot(c)
    declaration_id = c.post(
        "/declarations-perte", json=_payload_declaration(tache_id, produit_id)
    ).json()["id"]
    c.post(f"/declarations-perte/{declaration_id}/valider")

    assert c.post(f"/declarations-perte/{declaration_id}/valider").status_code == 409
    assert c.post(f"/declarations-perte/{declaration_id}/rejeter", json={}).status_code == 409


def test_produit_absent_de_la_composition_de_la_tache_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    _, tache_id, _ = _preparer_tache_de_depot(c)
    autre_produit_id = _creer_produit(c, nom="Assiette")

    reponse = c.post(
        "/declarations-perte", json=_payload_declaration(tache_id, autre_produit_id)
    )
    assert reponse.status_code == 422


def test_tache_de_chargement_est_rejetee(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    _, trajet_id = _creer_trajet(c)
    camion_id = _creer_camion(c)
    produit_id = _creer_produit(c)
    bloc_id = _creer_bloc(c, produit_id, 10, "BLOC-CHARGEMENT")
    tache_id = c.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "bloc_ids": [bloc_id],
        },
    ).json()["id"]

    reponse = c.post("/declarations-perte", json=_payload_declaration(tache_id, produit_id))
    assert reponse.status_code == 422


def test_tache_inexistante_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    produit_id = _creer_produit(c)
    reponse = c.post(
        "/declarations-perte",
        json=_payload_declaration("00000000-0000-0000-0000-000000000000", produit_id),
    )
    assert reponse.status_code == 404


def test_put_autorise_uniquement_tant_que_declaree(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    _, tache_id, produit_id = _preparer_tache_de_depot(c)
    declaration_id = c.post(
        "/declarations-perte", json=_payload_declaration(tache_id, produit_id, quantite_perdue=2)
    ).json()["id"]

    reponse = c.put(
        f"/declarations-perte/{declaration_id}",
        json=_payload_declaration(tache_id, produit_id, quantite_perdue=4),
    )
    assert reponse.status_code == 200
    assert reponse.json()["lignes"][0]["quantite_perdue"] == 4

    c.post(f"/declarations-perte/{declaration_id}/valider")

    reponse = c.put(
        f"/declarations-perte/{declaration_id}",
        json=_payload_declaration(tache_id, produit_id, quantite_perdue=1),
    )
    assert reponse.status_code == 409


def test_employe_ne_peut_pas_modifier_la_declaration_dun_autre_employe(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    """`en_tant_que_responsable` peut toujours modifier — c'est `en_tant_qu_employe`, auteur
    d'une déclaration d'un tiers, qui doit être refusé (voir décision 8/5 de la phase 40 :
    l'auteur ou un manager, jamais un autre employé)."""
    _, tache_id, produit_id = _preparer_tache_de_depot(en_tant_que_responsable)
    declaration_id = en_tant_que_responsable.post(
        "/declarations-perte", json=_payload_declaration(tache_id, produit_id)
    ).json()["id"]

    reponse = en_tant_qu_employe.put(
        f"/declarations-perte/{declaration_id}",
        json=_payload_declaration(tache_id, produit_id, quantite_perdue=1),
    )
    assert reponse.status_code == 403


def test_isolation_entreprise(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    _, tache_id, produit_id = _preparer_tache_de_depot(en_tant_que_responsable)
    declaration_id = en_tant_que_responsable.post(
        "/declarations-perte", json=_payload_declaration(tache_id, produit_id)
    ).json()["id"]

    assert (
        en_tant_que_autre_responsable.get(f"/declarations-perte/{declaration_id}").status_code
        == 404
    )
    assert en_tant_que_autre_responsable.get("/declarations-perte").json() == []
    assert (
        en_tant_que_autre_responsable.post(
            "/declarations-perte", json=_payload_declaration(tache_id, produit_id)
        ).status_code
        == 404
    )


def test_lister_filtre_par_tache_et_statut(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    _, tache_id, produit_id = _preparer_tache_de_depot(c)
    declaration_id = c.post(
        "/declarations-perte", json=_payload_declaration(tache_id, produit_id)
    ).json()["id"]
    c.post(f"/declarations-perte/{declaration_id}/valider")

    reponse = c.get("/declarations-perte", params={"tache_id": tache_id, "statut": "validee"})
    assert reponse.status_code == 200
    corps = reponse.json()
    assert len(corps) == 1
    assert corps[0]["id"] == declaration_id

    assert c.get("/declarations-perte", params={"statut": "declaree"}).json() == []
