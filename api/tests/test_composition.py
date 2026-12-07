from __future__ import annotations

from fastapi.testclient import TestClient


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
    reponse = client.post("/produits", json=payload)
    result: str = reponse.json()["id"]
    return result


def _creer_boite(client: TestClient, **overrides: object) -> str:
    payload: dict[str, object] = {
        "nom": "Boîte 12 verres",
        "longueur_cm": 40.0,
        "largeur_cm": 30.0,
        "hauteur_cm": 25.0,
        "poids_kg": 1.0,
        "stock_total": 10,
        "capacites": [],
        "prix_unitaire_eur": 3.0,
    }
    payload.update(overrides)
    reponse = client.post("/boites", json=payload)
    result: str = reponse.json()["id"]
    return result


def _bloc_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "identifiant": "BLOC-COMPO-1",
        "type_mobilite": "palette",
        "longueur_cm": 120.0,
        "largeur_cm": 80.0,
        "hauteur_cm": 100.0,
        "poids_kg": 82.0,
        "destination": "Lyon",
        "orientation_autorisee": True,
        "empilable": False,
        "fixation_contenu": "sangle",
    }
    payload.update(overrides)
    return payload


def test_estimation_avec_boite_exacte(en_tant_que_responsable: TestClient) -> None:
    produit_id = _creer_produit(en_tant_que_responsable)
    boite_id = _creer_boite(
        en_tant_que_responsable, capacites=[{"produit_id": produit_id, "quantite_max": 12}]
    )
    reponse = en_tant_que_responsable.post(
        "/blocs/estimer-composition",
        json={"composition": [{"produit_id": produit_id, "quantite": 36}]},
    )
    assert reponse.status_code == 200
    donnees = reponse.json()
    assert donnees["allocations"] == [
        {"boite_id": boite_id, "produit_id": produit_id, "nombre_boites": 3}
    ]
    assert donnees["avertissements"] == []


def test_estimation_avec_reste_arrondit_au_superieur(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(en_tant_que_responsable)
    _creer_boite(
        en_tant_que_responsable, capacites=[{"produit_id": produit_id, "quantite_max": 12}]
    )
    reponse = en_tant_que_responsable.post(
        "/blocs/estimer-composition",
        json={"composition": [{"produit_id": produit_id, "quantite": 40}]},
    )
    assert reponse.status_code == 200
    assert reponse.json()["allocations"][0]["nombre_boites"] == 4


def test_estimation_produit_sans_boite_compatible_reste_en_vrac(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(en_tant_que_responsable, poids_unitaire_kg=0.5)
    reponse = en_tant_que_responsable.post(
        "/blocs/estimer-composition",
        json={"composition": [{"produit_id": produit_id, "quantite": 24}]},
    )
    assert reponse.status_code == 200
    donnees = reponse.json()
    assert donnees["allocations"] == []
    assert donnees["poids_kg"] == 24 * 0.5


def test_estimation_produit_inexistant_renvoie_422(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/blocs/estimer-composition",
        json={
            "composition": [
                {"produit_id": "00000000-0000-0000-0000-000000000000", "quantite": 1}
            ]
        },
    )
    assert reponse.status_code == 422


def test_employe_ne_peut_pas_estimer_une_composition(en_tant_qu_employe: TestClient) -> None:
    reponse = en_tant_qu_employe.post(
        "/blocs/estimer-composition",
        json={
            "composition": [
                {"produit_id": "00000000-0000-0000-0000-000000000000", "quantite": 1}
            ]
        },
    )
    assert reponse.status_code == 403


def test_estimation_avertit_en_cas_de_depassement_de_stock_sans_bloquer(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(en_tant_que_responsable)
    _creer_boite(
        en_tant_que_responsable,
        stock_total=2,
        capacites=[{"produit_id": produit_id, "quantite_max": 12}],
    )
    # 36 verres / 12 par boîte = 3 boîtes nécessaires, pour un stock déclaré de 2.
    reponse = en_tant_que_responsable.post(
        "/blocs/estimer-composition",
        json={"composition": [{"produit_id": produit_id, "quantite": 36}]},
    )
    assert reponse.status_code == 200
    assert len(reponse.json()["avertissements"]) == 1


def test_estimation_prend_en_compte_les_autres_blocs_actifs(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(en_tant_que_responsable)
    _creer_boite(
        en_tant_que_responsable,
        stock_total=3,
        capacites=[{"produit_id": produit_id, "quantite_max": 12}],
    )
    # Un premier bloc utilise déjà 2 des 3 boîtes en stock.
    en_tant_que_responsable.post(
        "/blocs",
        json=_bloc_payload(composition=[{"produit_id": produit_id, "quantite": 24}]),
    )
    # Un second bloc en composition (pas encore enregistré) demande 1 boîte de plus : 2 + 1 = 3,
    # exactement le stock déclaré — pas d'avertissement.
    reponse = en_tant_que_responsable.post(
        "/blocs/estimer-composition",
        json={"composition": [{"produit_id": produit_id, "quantite": 12}]},
    )
    assert reponse.json()["avertissements"] == []

    # Un troisième appel qui dépasserait le stock restant déclenche bien un avertissement.
    reponse = en_tant_que_responsable.post(
        "/blocs/estimer-composition",
        json={"composition": [{"produit_id": produit_id, "quantite": 24}]},
    )
    assert len(reponse.json()["avertissements"]) == 1


def test_estimation_bloc_id_exclu_ignore_la_composition_deja_enregistree(
    en_tant_que_responsable: TestClient,
) -> None:
    produit_id = _creer_produit(en_tant_que_responsable)
    _creer_boite(
        en_tant_que_responsable,
        stock_total=3,
        capacites=[{"produit_id": produit_id, "quantite_max": 12}],
    )
    bloc_id = en_tant_que_responsable.post(
        "/blocs",
        json=_bloc_payload(composition=[{"produit_id": produit_id, "quantite": 36}]),
    ).json()["id"]

    # Sans exclusion : le bloc existant utilise déjà les 3 boîtes du stock, toute nouvelle
    # demande dépasse.
    reponse = en_tant_que_responsable.post(
        "/blocs/estimer-composition",
        json={"composition": [{"produit_id": produit_id, "quantite": 12}]},
    )
    assert len(reponse.json()["avertissements"]) == 1

    # En excluant ce bloc (cas de son édition), la même demande ne dépasse plus.
    reponse = en_tant_que_responsable.post(
        "/blocs/estimer-composition",
        json={
            "composition": [{"produit_id": produit_id, "quantite": 12}],
            "bloc_id_exclu": bloc_id,
        },
    )
    assert reponse.json()["avertissements"] == []


def test_creer_un_bloc_avec_composition_la_persiste(en_tant_que_responsable: TestClient) -> None:
    produit_id = _creer_produit(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/blocs",
        json=_bloc_payload(composition=[{"produit_id": produit_id, "quantite": 36}]),
    )
    assert reponse.status_code == 201
    assert reponse.json()["composition"] == [
        {
            "produit_id": produit_id,
            "quantite": 36,
            "prix_achat_unitaire_eur_au_moment": 1.5,
            "prix_vente_unitaire_eur_au_moment": 2.5,
        }
    ]
