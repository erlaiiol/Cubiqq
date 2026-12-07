"""Tests d'isolation cross-tenant (voir
[phase 24](../../docs/phase/phase-24-multi-tenant-fondations.md)) — un compte d'une entreprise
ne doit jamais pouvoir lire, modifier, supprimer ou lister une ressource d'une autre
entreprise. Couvre chaque type de ressource métier scopé par `entreprise_id`, pas seulement un
échantillon (voir la Definition of Done de la phase).

Convention : `en_tant_que_responsable` crée toutes les ressources (entreprise "Acme
Logistique"), `en_tant_que_autre_responsable` (entreprise "Concurrence SAS", voir
`api/tests/conftest.py::autre_entreprise`) tente ensuite d'y accéder — toujours 404, jamais
403 (pour ne pas confirmer l'existence de la ressource à une entreprise tierce).
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi.testclient import TestClient


@dataclass(frozen=True)
class _RessourcesTenantA:
    camion_id: str
    bloc_id: str
    produit_id: str
    boite_id: str
    journee_id: str
    employe_id: str
    mission_id: str
    trajet_id: str
    arret_id: str
    tache_id: str
    calcul_id: str
    client_id: str
    lieu_id: str
    observation_client_id: str
    observation_lieu_id: str
    habilitation_id: str
    indisponibilite_id: str


def _tout_creer(client: TestClient) -> _RessourcesTenantA:
    camion_id = client.post(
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

    bloc_id = client.post(
        "/blocs",
        json={
            "identifiant": "BLOC-1",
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

    produit_id = client.post(
        "/produits",
        json={
            "nom": "Verre romain",
            "poids_unitaire_kg": 0.2,
            "longueur_cm": 8.0,
            "largeur_cm": 8.0,
            "hauteur_cm": 12.0,
            "stock_total": 200,
            "prix_achat_unitaire_eur": 1.5,
            "prix_vente_unitaire_eur": 2.5,
        },
    ).json()["id"]

    boite_id = client.post(
        "/boites",
        json={
            "nom": "Boîte 12 verres",
            "longueur_cm": 40.0,
            "largeur_cm": 30.0,
            "hauteur_cm": 25.0,
            "poids_kg": 1.0,
            "stock_total": 10,
            "capacites": [],
            "prix_unitaire_eur": 3.0,
        },
    ).json()["id"]

    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée matin", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    arret_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    tache_id = client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
            "bloc_ids": [bloc_id],
        },
    ).json()["id"]
    calcul_id = client.post(
        "/calculs", json={"camion_ids": [camion_id], "bloc_ids": [bloc_id]}
    ).json()["id"]

    client_id = client.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    lieu_id = client.post(
        "/lieux", json={"nom": "Entrepôt Nord", "client_id": client_id}
    ).json()["id"]
    observation_client_id = client.post(
        f"/clients/{client_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Paye en retard."},
    ).json()["id"]
    observation_lieu_id = client.post(
        f"/lieux/{lieu_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Quai encombré."},
    ).json()["id"]

    habilitation_id = client.post(
        f"/employes/{employe_id}/habilitations",
        json={"libelle": "Permis poids lourd C"},
    ).json()["id"]
    indisponibilite_id = client.post(
        f"/employes/{employe_id}/indisponibilites",
        json={"debut_le": "2026-09-01", "fin_le": "2026-09-05"},
    ).json()["id"]

    return _RessourcesTenantA(
        camion_id=camion_id,
        bloc_id=bloc_id,
        produit_id=produit_id,
        boite_id=boite_id,
        journee_id=journee_id,
        employe_id=employe_id,
        mission_id=mission_id,
        trajet_id=trajet_id,
        arret_id=arret_id,
        tache_id=tache_id,
        calcul_id=calcul_id,
        client_id=client_id,
        lieu_id=lieu_id,
        observation_client_id=observation_client_id,
        observation_lieu_id=observation_lieu_id,
        habilitation_id=habilitation_id,
        indisponibilite_id=indisponibilite_id,
    )


def test_lecture_seule_dune_ressource_dune_autre_entreprise_renvoie_404(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    r = _tout_creer(en_tant_que_responsable)
    autre = en_tant_que_autre_responsable

    assert autre.get(f"/camions/{r.camion_id}").status_code == 404
    assert autre.get(f"/blocs/{r.bloc_id}").status_code == 404
    assert autre.get(f"/produits/{r.produit_id}").status_code == 404
    assert autre.get(f"/boites/{r.boite_id}").status_code == 404
    assert autre.get(f"/journees/{r.journee_id}").status_code == 404
    assert autre.get(f"/employes/{r.employe_id}").status_code == 404
    assert autre.get(f"/missions/{r.mission_id}").status_code == 404
    assert autre.get(f"/trajets/{r.trajet_id}").status_code == 404
    assert autre.get(f"/arrets/{r.arret_id}").status_code == 404
    assert autre.get(f"/taches/{r.tache_id}").status_code == 404
    assert autre.get(f"/calculs/{r.calcul_id}").status_code == 404
    assert autre.get(f"/clients/{r.client_id}").status_code == 404
    assert autre.get(f"/lieux/{r.lieu_id}").status_code == 404
    assert autre.get(f"/clients/{r.client_id}/observations").status_code == 404
    assert autre.get(f"/lieux/{r.lieu_id}/observations").status_code == 404
    assert autre.get(f"/clients/{r.client_id}/historique").status_code == 404
    assert autre.get(f"/employes/{r.employe_id}/habilitations").status_code == 404
    assert autre.get(f"/employes/{r.employe_id}/indisponibilites").status_code == 404


def test_listes_dune_entreprise_nexposent_jamais_les_ressources_dune_autre(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    _tout_creer(en_tant_que_responsable)
    autre = en_tant_que_autre_responsable

    assert autre.get("/camions").json() == []
    assert autre.get("/blocs").json() == []
    assert autre.get("/produits").json() == []
    assert autre.get("/boites").json() == []
    assert autre.get("/journees").json() == []
    assert autre.get("/employes").json() == []
    assert autre.get("/missions").json() == []
    assert autre.get("/trajets").json() == []
    assert autre.get("/arrets").json() == []
    assert autre.get("/taches").json() == []
    assert autre.get("/calculs").json() == []
    assert autre.get("/clients").json() == []
    assert autre.get("/lieux").json() == []


def test_modification_dune_ressource_dune_autre_entreprise_renvoie_404(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    r = _tout_creer(en_tant_que_responsable)
    autre = en_tant_que_autre_responsable

    assert (
        autre.put(
            f"/camions/{r.camion_id}",
            json={
                "nom": "Piraté",
                "longueur_int_cm": 1000.0,
                "largeur_int_cm": 250.0,
                "hauteur_int_cm": 250.0,
                "largeur_porte_cm": 240.0,
                "hauteur_porte_cm": 240.0,
                "poids_max_kg": 10_000.0,
            },
        ).status_code
        == 404
    )
    assert (
        autre.put(
            f"/produits/{r.produit_id}",
            json={
                "nom": "Piraté",
                "poids_unitaire_kg": 0.2,
                "longueur_cm": 8.0,
                "largeur_cm": 8.0,
                "hauteur_cm": 12.0,
                "stock_total": 200,
                "prix_achat_unitaire_eur": 1.5,
                "prix_vente_unitaire_eur": 2.5,
            },
        ).status_code
        == 404
    )
    assert (
        autre.put(
            f"/journees/{r.journee_id}", json={"date": "2026-10-01"}
        ).status_code
        == 404
    )
    assert autre.put(f"/employes/{r.employe_id}", json={"nom": "Piraté"}).status_code == 404
    assert (
        autre.put(
            f"/missions/{r.mission_id}",
            json={
                "nom": "Piraté",
                "journee_id": r.journee_id,
                "employe_ids": [r.employe_id],
            },
        ).status_code
        == 404
    )
    assert autre.put(f"/clients/{r.client_id}", json={"nom": "Piraté"}).status_code == 404
    assert (
        autre.put(f"/lieux/{r.lieu_id}", json={"nom": "Piraté"}).status_code == 404
    )
    assert (
        autre.patch(
            f"/clients/{r.client_id}/statut-relation", json={"statut_relation": "bonne"}
        ).status_code
        == 404
    )


def test_suppression_dune_ressource_dune_autre_entreprise_renvoie_404(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    r = _tout_creer(en_tant_que_responsable)
    autre = en_tant_que_autre_responsable

    assert autre.delete(f"/camions/{r.camion_id}").status_code == 404
    assert autre.delete(f"/blocs/{r.bloc_id}").status_code == 404
    assert autre.delete(f"/produits/{r.produit_id}").status_code == 404
    assert autre.delete(f"/boites/{r.boite_id}").status_code == 404
    assert autre.delete(f"/journees/{r.journee_id}").status_code == 404
    assert autre.delete(f"/employes/{r.employe_id}").status_code == 404
    assert autre.delete(f"/missions/{r.mission_id}").status_code == 404
    assert autre.delete(f"/trajets/{r.trajet_id}").status_code == 404
    assert autre.delete(f"/arrets/{r.arret_id}").status_code == 404
    assert autre.delete(f"/taches/{r.tache_id}").status_code == 404
    assert autre.delete(f"/clients/{r.client_id}").status_code == 404
    assert autre.delete(f"/lieux/{r.lieu_id}").status_code == 404
    assert (
        autre.delete(f"/employes/{r.employe_id}/habilitations/{r.habilitation_id}").status_code
        == 404
    )
    assert (
        autre.delete(
            f"/employes/{r.employe_id}/indisponibilites/{r.indisponibilite_id}"
        ).status_code
        == 404
    )

    # La ressource existe toujours bien pour son entreprise d'origine — la 404 ci-dessus est
    # une isolation, pas une suppression silencieuse réussie.
    assert en_tant_que_responsable.get(f"/camions/{r.camion_id}").status_code == 200


def test_referencer_une_ressource_dune_autre_entreprise_comme_parent_renvoie_404(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    """Pas seulement la lecture directe : une entreprise ne doit pas non plus pouvoir
    rattacher sa propre ressource à l'identifiant d'une ressource d'une autre entreprise (ex.
    un trajet à une mission qui ne lui appartient pas)."""
    r = _tout_creer(en_tant_que_responsable)
    autre = en_tant_que_autre_responsable

    assert (
        autre.post(
            "/trajets", json={"mission_id": r.mission_id, "nom": "Trajet pirate"}
        ).status_code
        == 404
    )
    assert (
        autre.post(
            "/arrets", json={"trajet_id": r.trajet_id, "libelle": "Arrêt pirate", "rang": 0}
        ).status_code
        == 404
    )
    assert (
        autre.post(
            "/taches",
            json={
                "trajet_id": r.trajet_id,
                "type_tache": "chargement",
                "rang": 0,
                "camion_id": r.camion_id,
            },
        ).status_code
        == 404
    )
    assert (
        autre.post(
            "/missions",
            json={
                "nom": "Mission pirate",
                "journee_id": r.journee_id,
                "employe_ids": [r.employe_id],
            },
        ).status_code
        == 404
    )
    assert (
        autre.post(
            "/blocs",
            json={
                "identifiant": "BLOC-pirate",
                "type_mobilite": "palette",
                "longueur_cm": 10.0,
                "largeur_cm": 10.0,
                "hauteur_cm": 10.0,
                "poids_kg": 1.0,
                "destination": "Ailleurs",
                "orientation_autorisee": True,
                "empilable": False,
                "fixation_contenu": "sangle",
                "camion_id": r.camion_id,
            },
        ).status_code
        == 404
    )
    assert (
        autre.post(
            "/boites",
            json={
                "nom": "Boîte pirate",
                "longueur_cm": 10.0,
                "largeur_cm": 10.0,
                "hauteur_cm": 10.0,
                "poids_kg": 1.0,
                "stock_total": 1,
                "prix_unitaire_eur": 1.0,
                "capacites": [{"produit_id": r.produit_id, "quantite_max": 1}],
            },
        ).status_code
        == 404
    )
    assert (
        autre.post(
            "/calculs", json={"camion_ids": [r.camion_id], "bloc_ids": [r.bloc_id]}
        ).status_code
        == 404
    )
    assert (
        autre.post("/lieux", json={"nom": "Lieu pirate", "client_id": r.client_id}).status_code
        == 404
    )
    assert (
        autre.post(
            "/blocs",
            json={
                "identifiant": "BLOC-pirate-lieu",
                "type_mobilite": "palette",
                "longueur_cm": 10.0,
                "largeur_cm": 10.0,
                "hauteur_cm": 10.0,
                "poids_kg": 1.0,
                "destination": "Ailleurs",
                "orientation_autorisee": True,
                "empilable": False,
                "fixation_contenu": "sangle",
                "lieu_id": r.lieu_id,
            },
        ).status_code
        == 404
    )
    assert (
        autre.post(
            f"/clients/{r.client_id}/observations",
            json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Pirate."},
        ).status_code
        == 404
    )
    assert (
        autre.post(
            f"/lieux/{r.lieu_id}/observations",
            json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Pirate."},
        ).status_code
        == 404
    )


def test_fiches_pdf_dune_autre_entreprise_renvoient_404(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    r = _tout_creer(en_tant_que_responsable)
    autre = en_tant_que_autre_responsable

    assert autre.get(f"/trajets/{r.trajet_id}/fiche-trajet.pdf").status_code == 404
    assert autre.get(f"/arrets/{r.arret_id}/fiche-client.pdf").status_code == 404


def test_vues_svg_dun_calcul_dune_autre_entreprise_renvoient_404(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    r = _tout_creer(en_tant_que_responsable)
    autre = en_tant_que_autre_responsable

    assert (
        autre.get(f"/calculs/{r.calcul_id}/camions/{r.camion_id}/vue-dessus.svg").status_code
        == 404
    )
    assert (
        autre.get(f"/calculs/{r.calcul_id}/camions/{r.camion_id}/vue-arriere.svg").status_code
        == 404
    )


def test_logo_entreprise_est_isole_par_tenant(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    en_tant_que_responsable.put(
        "/entreprise/logo",
        files={"fichier": ("logo.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 16, "image/png")},
    )
    assert en_tant_que_responsable.get("/entreprise/logo").status_code == 200
    # L'autre entreprise n'a jamais configuré de logo — elle ne doit surtout pas voir celui
    # d'Acme Logistique.
    assert en_tant_que_autre_responsable.get("/entreprise/logo").status_code == 404


def test_statistiques_dune_entreprise_nincluent_pas_lautre(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    _tout_creer(en_tant_que_responsable)
    reponse = en_tant_que_autre_responsable.get(
        "/statistiques/comptabilite", params={"debut": "2020-01-01", "fin": "2030-01-01"}
    )
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["par_journee"] == []
    assert corps["par_camion"] == []


def test_admin_na_acces_a_aucune_ressource_metier_tenant_scoped(
    en_tant_qu_admin: TestClient,
) -> None:
    """Voir [phase 24](../../docs/phase/phase-24-multi-tenant-fondations.md) — un compte
    `ADMIN` n'a pas d'entreprise (`entreprise_id` NULL) et ne peut donc, par construction,
    accéder à aucune ressource métier tenant-scoped (réservé aux routes admin de la
    [phase 25](../../docs/phase/phase-25-api-admin-entreprises.md), pas encore codées)."""
    assert en_tant_qu_admin.get("/camions").status_code == 403
    assert en_tant_qu_admin.get("/blocs").status_code == 403
    assert en_tant_qu_admin.get("/produits").status_code == 403
    assert en_tant_qu_admin.get("/boites").status_code == 403
    assert en_tant_qu_admin.get("/journees").status_code == 403
    assert en_tant_qu_admin.get("/employes").status_code == 403
    assert en_tant_qu_admin.get("/missions").status_code == 403
    assert en_tant_qu_admin.get("/trajets").status_code == 403
    assert en_tant_qu_admin.get("/arrets").status_code == 403
    assert en_tant_qu_admin.get("/taches").status_code == 403
    assert en_tant_qu_admin.get("/calculs").status_code == 403
    assert en_tant_qu_admin.get("/clients").status_code == 403
    assert en_tant_qu_admin.get("/lieux").status_code == 403
    assert en_tant_qu_admin.get("/entreprise/logo").status_code == 403
    assert (
        en_tant_qu_admin.get(
            "/statistiques/comptabilite", params={"debut": "2020-01-01", "fin": "2030-01-01"}
        ).status_code
        == 403
    )
