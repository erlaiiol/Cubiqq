from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import Tache


def _creer_trajet(client: TestClient) -> str:
    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée matin", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id: str = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    return trajet_id


def _creer_camion(client: TestClient) -> str:
    camion_id: str = client.post(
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
    return camion_id


def _creer_arret(client: TestClient, trajet_id: str, rang: int = 0) -> str:
    arret_id: str = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": rang}
    ).json()["id"]
    return arret_id


def _creer_bloc(client: TestClient, identifiant: str = "BLOC-1") -> str:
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
        },
    ).json()["id"]
    return bloc_id


def _creer_trajet_avec_employe(
    client: TestClient, taux_horaire_eur: float | None
) -> tuple[str, str]:
    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id: str = client.post(
        "/employes", json={"nom": "Alice", "taux_horaire_eur": taux_horaire_eur}
    ).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée matin", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id: str = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    return trajet_id, employe_id


def _creer_camion_avec_couts(
    client: TestClient, cout_par_km_eur: float | None, cout_fixe_journalier_eur: float | None
) -> str:
    camion_id: str = client.post(
        "/camions",
        json={
            "nom": "CAMION-COUTS",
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


def test_couts_ne_sont_pas_figes_avant_execution(en_tant_que_responsable: TestClient) -> None:
    """Voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — tant que
    `debute_le` n'est pas renseigné, aucun coût n'est figé."""
    c = en_tant_que_responsable
    trajet_id, _ = _creer_trajet_avec_employe(c, taux_horaire_eur=20.0)
    camion_id = _creer_camion_avec_couts(c, cout_par_km_eur=0.5, cout_fixe_journalier_eur=50.0)
    tache = c.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    ).json()
    assert tache["cout_camion_par_km_eur"] is None
    assert tache["cout_camion_fixe_journalier_eur"] is None
    assert tache["cout_horaire_execution_eur"] is None


def test_couts_sont_figes_quand_debute_le_est_renseigne(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    trajet_id, employe_id = _creer_trajet_avec_employe(c, taux_horaire_eur=20.0)
    camion_id = _creer_camion_avec_couts(c, cout_par_km_eur=0.5, cout_fixe_journalier_eur=50.0)
    tache_id = c.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    ).json()["id"]

    reponse = c.put(
        f"/taches/{tache_id}",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "execute_par_id": employe_id,
            "debute_le": "2026-09-01T08:00:00Z",
            "termine_le": "2026-09-01T09:00:00Z",
        },
    )
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["cout_camion_par_km_eur"] == 0.5
    assert corps["cout_camion_fixe_journalier_eur"] == 50.0
    assert corps["cout_horaire_execution_eur"] == 20.0


def test_couts_figes_ne_changent_pas_apres_modification_du_taux_courant(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir la Definition of Done de [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)
    — modifier `cout_par_km_eur`/`taux_horaire_eur` après l'exécution ne doit pas changer les
    coûts déjà figés sur la tâche."""
    c = en_tant_que_responsable
    trajet_id, employe_id = _creer_trajet_avec_employe(c, taux_horaire_eur=20.0)
    camion_id = _creer_camion_avec_couts(c, cout_par_km_eur=0.5, cout_fixe_journalier_eur=50.0)
    tache_id = c.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "execute_par_id": employe_id,
            "debute_le": "2026-09-01T08:00:00Z",
            "termine_le": "2026-09-01T09:00:00Z",
        },
    ).json()["id"]

    c.put(
        f"/camions/{camion_id}",
        json={
            "nom": "CAMION-COUTS",
            "longueur_int_cm": 1000.0,
            "largeur_int_cm": 250.0,
            "hauteur_int_cm": 250.0,
            "largeur_porte_cm": 240.0,
            "hauteur_porte_cm": 240.0,
            "poids_max_kg": 10_000.0,
            "cout_par_km_eur": 999.0,
            "cout_fixe_journalier_eur": 999.0,
        },
    )
    c.put(f"/employes/{employe_id}", json={"nom": "Alice", "taux_horaire_eur": 999.0})

    corps = c.get(f"/taches/{tache_id}").json()
    assert corps["cout_camion_par_km_eur"] == 0.5
    assert corps["cout_camion_fixe_journalier_eur"] == 50.0
    assert corps["cout_horaire_execution_eur"] == 20.0


def test_couts_taches_invisibles_au_role_employe(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    c = en_tant_que_responsable
    trajet_id, employe_id = _creer_trajet_avec_employe(c, taux_horaire_eur=20.0)
    camion_id = _creer_camion_avec_couts(c, cout_par_km_eur=0.5, cout_fixe_journalier_eur=50.0)
    tache_id = c.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "execute_par_id": employe_id,
            "debute_le": "2026-09-01T08:00:00Z",
            "termine_le": "2026-09-01T09:00:00Z",
        },
    ).json()["id"]

    corps_employe = en_tant_qu_employe.get(f"/taches/{tache_id}").json()
    assert corps_employe["cout_camion_par_km_eur"] is None
    assert corps_employe["cout_camion_fixe_journalier_eur"] is None
    assert corps_employe["cout_horaire_execution_eur"] is None

    corps_liste = en_tant_qu_employe.get("/taches").json()
    assert corps_liste[0]["cout_horaire_execution_eur"] is None


def test_responsable_peut_creer_une_tache_de_chargement(
    en_tant_que_responsable: TestClient,
) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    )
    assert reponse.status_code == 201
    assert reponse.json()["type_tache"] == "chargement"
    assert reponse.json()["arret_id"] is None


def test_tache_de_depot_avec_plusieurs_blocs(en_tant_que_responsable: TestClient) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    arret_id = _creer_arret(en_tant_que_responsable, trajet_id)
    bloc_1 = _creer_bloc(en_tant_que_responsable, "BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, "BLOC-2")

    reponse = en_tant_que_responsable.post(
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
    assert reponse.status_code == 201
    assert sorted(reponse.json()["bloc_ids"]) == sorted([bloc_1, bloc_2])


def test_tache_de_depot_sans_arret_est_rejetee(en_tant_que_responsable: TestClient) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/taches",
        json={"trajet_id": trajet_id, "type_tache": "depot", "rang": 0, "camion_id": camion_id},
    )
    assert reponse.status_code == 422


def test_tache_de_chargement_avec_arret_est_rejetee(en_tant_que_responsable: TestClient) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    arret_id = _creer_arret(en_tant_que_responsable, trajet_id)
    reponse = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "arret_id": arret_id,
        },
    )
    assert reponse.status_code == 422


def test_creer_tache_avec_camion_inexistant_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert reponse.status_code == 404


def test_creer_tache_avec_bloc_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    arret_id = _creer_arret(en_tant_que_responsable, trajet_id)
    reponse = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": 0,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": ["00000000-0000-0000-0000-000000000000"],
        },
    )
    assert reponse.status_code == 404


def test_deux_taches_au_meme_rang_dans_le_meme_trajet_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    )
    reponse = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "dechargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    )
    assert reponse.status_code == 409


def test_lire_tache_inexistante_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/taches/00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 404


def test_modifier_une_tache(en_tant_que_responsable: TestClient) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    tache_id = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    ).json()["id"]

    reponse = en_tant_que_responsable.put(
        f"/taches/{tache_id}",
        json={
            "trajet_id": trajet_id,
            "type_tache": "dechargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    )
    assert reponse.status_code == 200
    assert reponse.json()["type_tache"] == "dechargement"


def test_mettre_deux_fois_a_la_corbeille_une_tache_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    tache_id = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    ).json()["id"]
    en_tant_que_responsable.delete(f"/taches/{tache_id}")

    reponse = en_tant_que_responsable.delete(f"/taches/{tache_id}")
    assert reponse.status_code == 409


def test_restaurer_une_tache_pas_a_la_corbeille_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    tache_id = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    ).json()["id"]
    reponse = en_tant_que_responsable.post(f"/taches/{tache_id}/restaurer")
    assert reponse.status_code == 404


def test_restaurer_une_tache_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    tache_id = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    ).json()["id"]
    en_tant_que_responsable.delete(f"/taches/{tache_id}")

    tache = db_session.get(Tache, tache_id)
    assert tache is not None
    tache.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/taches/{tache_id}/restaurer")
    assert reponse.status_code == 410


def test_mettre_a_la_corbeille_et_restaurer_une_tache(en_tant_que_responsable: TestClient) -> None:
    trajet_id = _creer_trajet(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    tache_id = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    ).json()["id"]

    assert en_tant_que_responsable.delete(f"/taches/{tache_id}").status_code == 200
    assert en_tant_que_responsable.get("/taches").json() == []

    reponse = en_tant_que_responsable.post(f"/taches/{tache_id}/restaurer")
    assert reponse.status_code == 200
    assert len(en_tant_que_responsable.get("/taches").json()) == 1
