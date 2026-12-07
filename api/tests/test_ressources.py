"""Tests pour la phase 31 — aptitude et disponibilité des ressources (voir
[phase 31](../../docs/phase/phase-31-aptitude-disponibilite-ressources.md)) : statut
opérationnel du camion, téléphone/habilitations/indisponibilités de l'employé, et les
avertissements non bloquants qui en découlent sur les missions/tâches.
"""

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


def _creer_camion(client: TestClient, **overrides: object) -> str:
    reponse = client.post("/camions", json=_camion_payload(**overrides))
    assert reponse.status_code == 201, reponse.text
    camion_id: str = reponse.json()["id"]
    return camion_id


def _creer_employe(client: TestClient, nom: str = "Alice", **overrides: object) -> str:
    payload: dict[str, object] = {"nom": nom}
    payload.update(overrides)
    reponse = client.post("/employes", json=payload)
    assert reponse.status_code == 201, reponse.text
    employe_id: str = reponse.json()["id"]
    return employe_id


def _creer_journee(client: TestClient, date: str = "2026-09-01") -> str:
    reponse: str = client.post("/journees", json={"date": date}).json()["id"]
    return reponse


def _creer_mission(client: TestClient, employe_id: str, date: str = "2026-09-01") -> str:
    journee_id = _creer_journee(client, date)
    reponse = client.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    )
    assert reponse.status_code == 201, reponse.text
    mission_id: str = reponse.json()["id"]
    return mission_id


# --- Statut opérationnel du camion --------------------------------------------------------


def test_camion_cree_avec_le_statut_en_service_par_defaut(
    en_tant_que_responsable: TestClient,
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    assert en_tant_que_responsable.get(f"/camions/{camion_id}").json()["statut"] == "en_service"


def test_camion_peut_etre_mis_en_maintenance(en_tant_que_responsable: TestClient) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    reponse = en_tant_que_responsable.put(
        f"/camions/{camion_id}", json=_camion_payload(statut="en_maintenance")
    )
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "en_maintenance"


# --- Téléphone employé ---------------------------------------------------------------------


def test_employe_avec_telephone(en_tant_que_responsable: TestClient) -> None:
    employe_id = _creer_employe(en_tant_que_responsable, telephone="0601020304")
    assert (
        en_tant_que_responsable.get(f"/employes/{employe_id}").json()["telephone"]
        == "0601020304"
    )


# --- Habilitations ---------------------------------------------------------------------------


def test_creer_lister_et_supprimer_une_habilitation(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = _creer_employe(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        f"/employes/{employe_id}/habilitations",
        json={"libelle": "Permis poids lourd C", "expire_le": "2027-01-01"},
    )
    assert reponse.status_code == 201, reponse.text
    habilitation_id = reponse.json()["id"]

    liste = en_tant_que_responsable.get(f"/employes/{employe_id}/habilitations").json()
    assert len(liste) == 1
    assert liste[0]["libelle"] == "Permis poids lourd C"

    reponse = en_tant_que_responsable.delete(
        f"/employes/{employe_id}/habilitations/{habilitation_id}"
    )
    assert reponse.status_code == 204
    assert en_tant_que_responsable.get(f"/employes/{employe_id}/habilitations").json() == []


def test_creer_une_habilitation_sur_un_employe_inexistant_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.post(
        "/employes/00000000-0000-0000-0000-000000000000/habilitations",
        json={"libelle": "CACES"},
    )
    assert reponse.status_code == 404


def test_employe_ne_peut_pas_creer_une_habilitation(en_tant_qu_employe: TestClient) -> None:
    reponse = en_tant_qu_employe.post(
        "/employes/00000000-0000-0000-0000-000000000000/habilitations",
        json={"libelle": "CACES"},
    )
    assert reponse.status_code == 403


# --- Indisponibilités ------------------------------------------------------------------------


def test_creer_lister_et_supprimer_une_indisponibilite(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = _creer_employe(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        f"/employes/{employe_id}/indisponibilites",
        json={"debut_le": "2026-09-10", "fin_le": "2026-09-20", "motif": "Congés"},
    )
    assert reponse.status_code == 201, reponse.text
    indisponibilite_id = reponse.json()["id"]

    liste = en_tant_que_responsable.get(f"/employes/{employe_id}/indisponibilites").json()
    assert len(liste) == 1

    reponse = en_tant_que_responsable.delete(
        f"/employes/{employe_id}/indisponibilites/{indisponibilite_id}"
    )
    assert reponse.status_code == 204
    assert en_tant_que_responsable.get(f"/employes/{employe_id}/indisponibilites").json() == []


def test_indisponibilite_avec_fin_avant_debut_est_rejetee(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = _creer_employe(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        f"/employes/{employe_id}/indisponibilites",
        json={"debut_le": "2026-09-20", "fin_le": "2026-09-10"},
    )
    assert reponse.status_code == 422


# --- Avertissements non bloquants sur mission/tâche -------------------------------------------


def test_mission_sans_probleme_ne_produit_aucun_avertissement(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = _creer_employe(en_tant_que_responsable)
    mission_id = _creer_mission(en_tant_que_responsable, employe_id)
    assert (
        en_tant_que_responsable.get(f"/missions/{mission_id}").json()["avertissements_ressources"]
        == []
    )


def test_mission_avec_employe_indisponible_produit_un_avertissement(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = _creer_employe(en_tant_que_responsable)
    en_tant_que_responsable.post(
        f"/employes/{employe_id}/indisponibilites",
        json={"debut_le": "2026-09-01", "fin_le": "2026-09-05"},
    )
    mission_id = _creer_mission(en_tant_que_responsable, employe_id, date="2026-09-03")
    avertissements = en_tant_que_responsable.get(f"/missions/{mission_id}").json()[
        "avertissements_ressources"
    ]
    assert len(avertissements) == 1
    assert "indisponible" in avertissements[0]


def test_mission_avec_habilitation_expiree_produit_un_avertissement(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = _creer_employe(en_tant_que_responsable)
    en_tant_que_responsable.post(
        f"/employes/{employe_id}/habilitations",
        json={"libelle": "CACES R489", "expire_le": "2026-08-01"},
    )
    mission_id = _creer_mission(en_tant_que_responsable, employe_id, date="2026-09-03")
    avertissements = en_tant_que_responsable.get(f"/missions/{mission_id}").json()[
        "avertissements_ressources"
    ]
    assert len(avertissements) == 1
    assert "CACES R489" in avertissements[0]


def test_mission_avec_habilitation_pas_encore_expiree_ne_produit_pas_avertissement(
    en_tant_que_responsable: TestClient,
) -> None:
    employe_id = _creer_employe(en_tant_que_responsable)
    en_tant_que_responsable.post(
        f"/employes/{employe_id}/habilitations",
        json={"libelle": "CACES R489", "expire_le": "2026-12-01"},
    )
    mission_id = _creer_mission(en_tant_que_responsable, employe_id, date="2026-09-03")
    assert (
        en_tant_que_responsable.get(f"/missions/{mission_id}").json()["avertissements_ressources"]
        == []
    )


def test_tache_avec_camion_hors_service_produit_un_avertissement(
    en_tant_que_responsable: TestClient,
) -> None:
    client = en_tant_que_responsable
    employe_id = _creer_employe(client)
    mission_id = _creer_mission(client, employe_id)
    trajet_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    camion_id = _creer_camion(client, statut="hors_service")

    reponse = client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "bloc_ids": [],
        },
    )
    assert reponse.status_code == 201, reponse.text
    avertissements = reponse.json()["avertissements_ressources"]
    assert len(avertissements) == 1
    assert "hors service" in avertissements[0]


def test_tache_avec_camion_en_service_ne_produit_pas_avertissement(
    en_tant_que_responsable: TestClient,
) -> None:
    client = en_tant_que_responsable
    employe_id = _creer_employe(client)
    mission_id = _creer_mission(client, employe_id)
    trajet_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    camion_id = _creer_camion(client)

    reponse = client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "bloc_ids": [],
        },
    )
    assert reponse.status_code == 201, reponse.text
    assert reponse.json()["avertissements_ressources"] == []
