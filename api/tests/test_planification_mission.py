"""Tests pour `POST /missions/{id}/planifier` (voir
[phase 13](../docs/phase/phase-13-planification-automatique.md)).
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models import Arret, Tache, Trajet


def _creer_journee(client: TestClient, date: str = "2026-09-01") -> str:
    reponse: str = client.post("/journees", json={"date": date}).json()["id"]
    return reponse


def _creer_employe(client: TestClient, nom: str = "Alice") -> str:
    reponse: str = client.post("/employes", json={"nom": nom}).json()["id"]
    return reponse


def _creer_mission(client: TestClient) -> str:
    journee_id = _creer_journee(client)
    employe_id = _creer_employe(client)
    reponse = client.post(
        "/missions",
        json={"nom": "Tournée auto", "journee_id": journee_id, "employe_ids": [employe_id]},
    )
    assert reponse.status_code == 201, reponse.text
    mission_id: str = reponse.json()["id"]
    return mission_id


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
    camion_id: str = reponse.json()["id"]
    return camion_id


def _creer_bloc(client: TestClient, **overrides: object) -> str:
    payload: dict[str, object] = {
        "identifiant": "BLOC-1",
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
    bloc_id: str = reponse.json()["id"]
    return bloc_id


def test_planification_nominale_genere_trajet_arrets_taches(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_lyon = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-LYON", destination="Lyon")
    bloc_paris = _creer_bloc(
        en_tant_que_responsable, identifiant="BLOC-PARIS", destination="Paris"
    )

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_lyon, bloc_paris],
            "camion_ids_disponibles": [camion_id],
            "arrets": ["Lyon", "Paris"],
        },
    )
    assert reponse.status_code == 201, reponse.text
    corps = reponse.json()
    assert corps["mission_id"] == mission_id
    assert corps["statut"] == "succes"
    assert corps["camion_ids"] == [camion_id]
    assert set(corps["bloc_ids"]) == {bloc_lyon, bloc_paris}

    trajets = en_tant_que_responsable.get("/trajets").json()
    trajet = next(t for t in trajets if t["mission_id"] == mission_id)
    tous_les_arrets = en_tant_que_responsable.get("/arrets").json()
    arrets = sorted(
        (a for a in tous_les_arrets if a["trajet_id"] == trajet["id"]), key=lambda a: a["rang"]
    )
    assert [a["libelle"] for a in arrets] == ["Lyon", "Paris"]

    toutes_les_taches = en_tant_que_responsable.get("/taches").json()
    taches = sorted(
        (t for t in toutes_les_taches if t["trajet_id"] == trajet["id"]), key=lambda t: t["rang"]
    )
    # Chargement d'abord, puis dépôt à Lyon, puis dépôt à Paris — un seul camion, tout dans
    # une seule tâche de chargement.
    assert [t["type_tache"] for t in taches] == ["chargement", "depot", "depot"]
    assert set(taches[0]["bloc_ids"]) == {bloc_lyon, bloc_paris}
    assert taches[1]["bloc_ids"] == [bloc_lyon]
    assert taches[1]["arret_id"] == arrets[0]["id"]
    assert taches[2]["bloc_ids"] == [bloc_paris]
    assert taches[2]["arret_id"] == arrets[1]["id"]


def test_planification_ignore_un_camion_hors_service_du_pool_candidat(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir [phase 31](../../docs/phase/phase-31-aptitude-disponibilite-ressources.md) — un
    camion hors service n'est jamais un candidat, même explicitement listé dans
    `camion_ids_disponibles` : exclu silencieusement du pool, pas un refus serveur."""
    camion_en_service = _creer_camion(en_tant_que_responsable, nom="EN-SERVICE")
    camion_hors_service = _creer_camion(
        en_tant_que_responsable, nom="HORS-SERVICE", statut="hors_service"
    )
    mission_id = _creer_mission(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_id],
            "camion_ids_disponibles": [camion_hors_service, camion_en_service],
            "arrets": ["Lyon"],
        },
    )
    assert reponse.status_code == 201, reponse.text
    assert reponse.json()["camion_ids"] == [camion_en_service]


def test_planification_minimise_le_nombre_de_camions_utilises(
    en_tant_que_responsable: TestClient,
) -> None:
    # Un seul grand camion suffit pour les deux blocs, même si un second camion (plus petit,
    # inutile) est proposé dans le pool candidat.
    camion_grand = _creer_camion(en_tant_que_responsable, nom="GRAND")
    camion_petit = _creer_camion(
        en_tant_que_responsable, nom="PETIT", longueur_int_cm=100.0, poids_max_kg=60.0
    )
    mission_id = _creer_mission(en_tant_que_responsable)
    bloc_1 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-2")

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_1, bloc_2],
            "camion_ids_disponibles": [camion_petit, camion_grand],
            "arrets": ["Lyon"],
        },
    )
    assert reponse.status_code == 201, reponse.text
    assert reponse.json()["camion_ids"] == [camion_grand]


def test_planification_utilise_deux_camions_si_necessaire(
    en_tant_que_responsable: TestClient,
) -> None:
    # Chaque camion a une charge utile de 60 kg — assez pour un seul bloc de 50 kg, pas deux.
    # L'affectation grossière (poids/volume, avant tout placement géométrique fin — voir
    # `engine/assignment.py`) doit donc répartir les deux blocs sur deux camions distincts,
    # même si un troisième candidat identique est proposé.
    camions = [
        _creer_camion(en_tant_que_responsable, nom=f"CAMION-{i}", poids_max_kg=60.0)
        for i in range(3)
    ]
    mission_id = _creer_mission(en_tant_que_responsable)
    bloc_1 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-1")
    bloc_2 = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-2")

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_1, bloc_2],
            "camion_ids_disponibles": camions,
            "arrets": ["Lyon"],
        },
    )
    assert reponse.status_code == 201, reponse.text
    assert len(reponse.json()["camion_ids"]) == 2


def test_planification_bloc_sans_arret_correspondant_renvoie_422_sans_effet_de_bord(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable, destination="Marseille")

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_id],
            "camion_ids_disponibles": [camion_id],
            "arrets": ["Lyon"],
        },
    )
    assert reponse.status_code == 422, reponse.text
    assert "BLOC-1" in reponse.text
    assert db_session.scalars(select(Trajet)).first() is None
    assert db_session.scalars(select(Arret)).first() is None
    assert db_session.scalars(select(Tache)).first() is None


def test_planification_infaisable_meme_avec_tous_les_camions_renvoie_422(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    camion_id = _creer_camion(
        en_tant_que_responsable, longueur_int_cm=10.0, largeur_int_cm=10.0, hauteur_int_cm=10.0
    )
    bloc_id = _creer_bloc(en_tant_que_responsable)

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_id],
            "camion_ids_disponibles": [camion_id],
            "arrets": ["Lyon"],
        },
    )
    assert reponse.status_code == 422, reponse.text
    assert db_session.scalars(select(Trajet)).first() is None


def test_planification_mission_deja_planifiee_renvoie_409(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)
    donnees = {
        "bloc_ids": [bloc_id],
        "camion_ids_disponibles": [camion_id],
        "arrets": ["Lyon"],
    }
    premiere = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier", json=donnees
    )
    assert premiere.status_code == 201, premiere.text

    seconde = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier", json=donnees
    )
    assert seconde.status_code == 409, seconde.text


def test_planification_arrets_dupliques_renvoie_422(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_id],
            "camion_ids_disponibles": [camion_id],
            "arrets": ["Lyon", "Lyon"],
        },
    )
    assert reponse.status_code == 422, reponse.text


def test_planification_avec_bloc_inexistant_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": ["00000000-0000-0000-0000-000000000000"],
            "camion_ids_disponibles": [camion_id],
            "arrets": ["Lyon"],
        },
    )
    assert reponse.status_code == 404


def test_planification_avec_camion_inexistant_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_id],
            "camion_ids_disponibles": ["00000000-0000-0000-0000-000000000000"],
            "arrets": ["Lyon"],
        },
    )
    assert reponse.status_code == 404


def test_planification_avec_bloc_a_la_corbeille_renvoie_409(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)
    assert en_tant_que_responsable.delete(f"/blocs/{bloc_id}").status_code == 200

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_id],
            "camion_ids_disponibles": [camion_id],
            "arrets": ["Lyon"],
        },
    )
    assert reponse.status_code == 409


def test_planification_arret_avec_libelle_vide_renvoie_422(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_id],
            "camion_ids_disponibles": [camion_id],
            "arrets": ["   "],
        },
    )
    assert reponse.status_code == 422


def test_planification_deux_camions_a_destinations_disjointes_ne_cree_pas_de_tache_inutile(
    en_tant_que_responsable: TestClient,
) -> None:
    """Chaque camion ne dépose que là où il a effectivement un bloc — pas de tâche de dépôt
    vide pour un arrêt qui ne le concerne pas.
    """
    camion_1 = _creer_camion(en_tant_que_responsable, nom="CAMION-1", poids_max_kg=60.0)
    camion_2 = _creer_camion(en_tant_que_responsable, nom="CAMION-2", poids_max_kg=60.0)
    mission_id = _creer_mission(en_tant_que_responsable)
    bloc_lyon = _creer_bloc(en_tant_que_responsable, identifiant="BLOC-LYON", destination="Lyon")
    bloc_paris = _creer_bloc(
        en_tant_que_responsable, identifiant="BLOC-PARIS", destination="Paris"
    )

    reponse = en_tant_que_responsable.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_lyon, bloc_paris],
            "camion_ids_disponibles": [camion_1, camion_2],
            "arrets": ["Lyon", "Paris"],
        },
    )
    assert reponse.status_code == 201, reponse.text
    assert len(reponse.json()["camion_ids"]) == 2

    trajets = en_tant_que_responsable.get("/trajets").json()
    trajet = next(t for t in trajets if t["mission_id"] == mission_id)
    toutes_les_taches = en_tant_que_responsable.get("/taches").json()
    taches = [t for t in toutes_les_taches if t["trajet_id"] == trajet["id"]]
    # 2 camions, chacun avec 1 bloc à destination unique : un chargement + un seul dépôt
    # chacun, jamais un dépôt vide pour l'autre arrêt.
    assert len(taches) == 4
    depots = [t for t in taches if t["type_tache"] == "depot"]
    assert len(depots) == 2
    for depot in depots:
        assert len(depot["bloc_ids"]) == 1


def test_employe_ne_peut_pas_planifier_une_mission(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    camion_id = _creer_camion(en_tant_que_responsable)
    bloc_id = _creer_bloc(en_tant_que_responsable)

    reponse = en_tant_qu_employe.post(
        f"/missions/{mission_id}/planifier",
        json={
            "bloc_ids": [bloc_id],
            "camion_ids_disponibles": [camion_id],
            "arrets": ["Lyon"],
        },
    )
    assert reponse.status_code == 403
