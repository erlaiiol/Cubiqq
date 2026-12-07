from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import Trajet


def _creer_mission(client: TestClient) -> str:
    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id: str = client.post(
        "/missions",
        json={"nom": "Tournée matin", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    return mission_id


def test_responsable_peut_creer_un_trajet(en_tant_que_responsable: TestClient) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    )
    assert reponse.status_code == 201
    assert reponse.json()["nom"] == "Trajet A"


def test_employe_ne_peut_pas_creer_un_trajet(en_tant_qu_employe: TestClient) -> None:
    reponse = en_tant_qu_employe.post(
        "/trajets", json={"mission_id": "00000000-0000-0000-0000-000000000000", "nom": "Trajet A"}
    )
    assert reponse.status_code == 403


def test_creer_trajet_avec_mission_inexistante_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.post(
        "/trajets",
        json={"mission_id": "00000000-0000-0000-0000-000000000000", "nom": "Trajet A"},
    )
    assert reponse.status_code == 404


def test_distance_km_est_persistee(en_tant_que_responsable: TestClient) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A", "distance_km": 42.5}
    )
    assert reponse.status_code == 201
    assert reponse.json()["distance_km"] == 42.5


def test_distance_km_negative_est_rejetee(en_tant_que_responsable: TestClient) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    reponse = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A", "distance_km": -1.0}
    )
    assert reponse.status_code == 422


def test_creer_et_lister_les_frais_dun_trajet(en_tant_que_responsable: TestClient) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]

    reponse = en_tant_que_responsable.post(
        f"/trajets/{trajet_id}/frais",
        json={"categorie": "peage", "montant_eur": 12.5, "constate_le": "2026-09-01"},
    )
    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["categorie"] == "peage"
    assert corps["montant_eur"] == 12.5
    assert corps["trajet_id"] == trajet_id

    en_tant_que_responsable.post(
        f"/trajets/{trajet_id}/frais",
        json={"categorie": "parking", "montant_eur": 5.0, "constate_le": "2026-09-02"},
    )
    frais = en_tant_que_responsable.get(f"/trajets/{trajet_id}/frais").json()
    assert len(frais) == 2


def test_employe_ne_peut_pas_creer_de_frais_trajet(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    reponse = en_tant_qu_employe.post(
        f"/trajets/{trajet_id}/frais",
        json={"categorie": "amende", "montant_eur": 90.0, "constate_le": "2026-09-01"},
    )
    assert reponse.status_code == 403


def test_isolation_entreprise_sur_les_frais_de_trajet(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    """Voir docs/phase/phase-38-durcissement-multi-tenant-doc.md — endpoint déjà correctement
    scopé dans le code (`get_trajet_actif_ou_404`/`FraisTrajetORM.entreprise_id`) mais jamais
    couvert par un test d'isolation dédié avant cette phase."""
    mission_id = _creer_mission(en_tant_que_responsable)
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    en_tant_que_responsable.post(
        f"/trajets/{trajet_id}/frais",
        json={"categorie": "peage", "montant_eur": 12.5, "constate_le": "2026-09-01"},
    )

    assert (
        en_tant_que_autre_responsable.post(
            f"/trajets/{trajet_id}/frais",
            json={"categorie": "amende", "montant_eur": 90.0, "constate_le": "2026-09-01"},
        ).status_code
        == 404
    )
    assert en_tant_que_autre_responsable.get(f"/trajets/{trajet_id}/frais").status_code == 404


def test_frais_trajet_montant_negatif_est_rejete(en_tant_que_responsable: TestClient) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    reponse = en_tant_que_responsable.post(
        f"/trajets/{trajet_id}/frais",
        json={"categorie": "autre", "montant_eur": -1.0, "constate_le": "2026-09-01"},
    )
    assert reponse.status_code == 422


def test_modifier_un_trajet(en_tant_que_responsable: TestClient) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    reponse = en_tant_que_responsable.put(
        f"/trajets/{trajet_id}", json={"mission_id": mission_id, "nom": "Trajet renommé"}
    )
    assert reponse.status_code == 200
    assert reponse.json()["nom"] == "Trajet renommé"


def test_mettre_a_la_corbeille_un_trajet_cache_ses_arrets_et_taches(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    arret_id = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    camion_id = en_tant_que_responsable.post(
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
    tache_id = en_tant_que_responsable.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    ).json()["id"]

    reponse = en_tant_que_responsable.delete(f"/trajets/{trajet_id}")
    assert reponse.status_code == 200

    assert en_tant_que_responsable.get("/arrets").json() == []
    assert en_tant_que_responsable.get("/taches").json() == []
    assert en_tant_que_responsable.get(f"/arrets/{arret_id}").json()["supprime_le"] is not None
    assert en_tant_que_responsable.get(f"/taches/{tache_id}").json()["supprime_le"] is not None


def test_creer_arret_sous_trajet_a_la_corbeille_est_refuse(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    en_tant_que_responsable.delete(f"/trajets/{trajet_id}")

    reponse = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    )
    assert reponse.status_code == 409


def test_mettre_a_la_corbeille_et_restaurer_un_trajet(en_tant_que_responsable: TestClient) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    arret_id = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    en_tant_que_responsable.delete(f"/trajets/{trajet_id}")

    reponse = en_tant_que_responsable.post(f"/trajets/{trajet_id}/restaurer")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is None
    assert en_tant_que_responsable.get(f"/arrets/{arret_id}").json()["supprime_le"] is None


def test_restaurer_un_trajet_ne_ressuscite_pas_un_arret_supprime_independamment(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir phase 12 : même garde-fou que pour Journée → Mission et Mission → Trajet, au
    niveau Trajet → Arrêt.
    """
    client = en_tant_que_responsable
    mission_id = _creer_mission(client)
    trajet_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    arret_a_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    arret_b_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Marseille", "rang": 1}
    ).json()["id"]

    assert client.delete(f"/arrets/{arret_a_id}").status_code == 200

    assert client.delete(f"/trajets/{trajet_id}").status_code == 200
    assert client.post(f"/trajets/{trajet_id}/restaurer").status_code == 200

    arret_a = client.get(f"/arrets/{arret_a_id}").json()
    arret_b = client.get(f"/arrets/{arret_b_id}").json()
    assert arret_a["supprime_le"] is not None
    assert arret_b["supprime_le"] is None


def test_restaurer_un_trajet_pas_a_la_corbeille_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    reponse = en_tant_que_responsable.post(f"/trajets/{trajet_id}/restaurer")
    assert reponse.status_code == 404


def test_restaurer_un_trajet_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    mission_id = _creer_mission(en_tant_que_responsable)
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    en_tant_que_responsable.delete(f"/trajets/{trajet_id}")

    # Le délai de 7 jours n'est pas simulable via l'API (PUT ne touche pas `supprime_le`) —
    # on recule directement la date en base pour simuler l'écoulement du temps.
    trajet = db_session.get(Trajet, trajet_id)
    assert trajet is not None
    trajet.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = en_tant_que_responsable.post(f"/trajets/{trajet_id}/restaurer")
    assert reponse.status_code == 410


def _creer_camion(client: TestClient, nom: str = "CAMION-AVALIDER") -> str:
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


def _creer_produit(client: TestClient) -> str:
    produit_id: str = client.post(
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
    return produit_id


def _creer_bloc(client: TestClient, produit_id: str) -> str:
    bloc_id: str = client.post(
        "/blocs",
        json={
            "identifiant": "BLOC-AVALIDER",
            "type_mobilite": "palette",
            "longueur_cm": 120.0,
            "largeur_cm": 80.0,
            "hauteur_cm": 100.0,
            "poids_kg": 82.0,
            "destination": "Lyon",
            "orientation_autorisee": True,
            "empilable": False,
            "fixation_contenu": "sangle",
            "composition": [{"produit_id": produit_id, "quantite": 10}],
        },
    ).json()["id"]
    return bloc_id


def _preparer_trajet_avec_tache(
    client: TestClient, date_journee: str = "2026-09-01"
) -> tuple[str, str, str]:
    """Retourne `(trajet_id, tache_id, produit_id)` — une tâche de dépôt active, camion + bloc +
    produit prêts pour une déclaration de perte, une observation ou un incident. `date_journee`
    distincte requise pour créer plus d'un trajet dans un même test (`uq_journee_entreprise_date`,
    voir `Journee` dans `api/models.py`)."""
    journee_id = client.post("/journees", json={"date": date_journee}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id: str = client.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id: str = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    camion_id = _creer_camion(client)
    arret_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon", "rang": 0}
    ).json()["id"]
    produit_id = _creer_produit(client)
    bloc_id = _creer_bloc(client, produit_id)
    tache_id: str = client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": 0,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_id],
        },
    ).json()["id"]
    return trajet_id, tache_id, produit_id


def test_a_valider_agrege_les_quatre_types_de_capture_declaree(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    """Voir [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md) — l'écran
    ouvert par le scan du QR pointeur du trajet."""
    c = en_tant_que_responsable
    trajet_id, tache_id, produit_id = _preparer_trajet_avec_tache(c)
    client_id = c.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]
    lieu_id = c.post("/lieux", json={"nom": "Entrepôt Nord"}).json()["id"]

    observation_client_id = en_tant_qu_employe.post(
        f"/clients/{client_id}/observations",
        json={
            "categorie": "defaut",
            "constate_le": "2026-09-01",
            "texte": "Client absent.",
            "tache_id": tache_id,
        },
    ).json()["id"]
    observation_lieu_id = en_tant_qu_employe.post(
        f"/lieux/{lieu_id}/observations",
        json={
            "categorie": "defaut",
            "constate_le": "2026-09-01",
            "texte": "Quai encombré.",
            "tache_id": tache_id,
        },
    ).json()["id"]
    incident_id = en_tant_qu_employe.post(
        "/incidents",
        json={
            "categorie": "dommage",
            "constate_le": "2026-09-01T10:00:00Z",
            "texte": "Verre cassé.",
            "tache_id": tache_id,
            "cout_estime_eur": 20.0,
        },
    ).json()["id"]
    declaration_id = en_tant_qu_employe.post(
        "/declarations-perte",
        json={"tache_id": tache_id, "lignes": [{"produit_id": produit_id, "quantite_perdue": 2}]},
    ).json()["id"]

    reponse = c.get(f"/trajets/{trajet_id}/a-valider")
    assert reponse.status_code == 200
    corps = reponse.json()
    assert [o["id"] for o in corps["observations_client"]] == [observation_client_id]
    assert [o["id"] for o in corps["observations_lieu"]] == [observation_lieu_id]
    assert [i["id"] for i in corps["incidents"]] == [incident_id]
    assert [d["id"] for d in corps["declarations_perte"]] == [declaration_id]


def test_a_valider_exclut_les_captures_deja_validees_ou_rejetees(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    c = en_tant_que_responsable
    trajet_id, tache_id, _ = _preparer_trajet_avec_tache(c)
    client_id = c.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]

    observation_id = en_tant_qu_employe.post(
        f"/clients/{client_id}/observations",
        json={
            "categorie": "defaut",
            "constate_le": "2026-09-01",
            "texte": "Client absent.",
            "tache_id": tache_id,
        },
    ).json()["id"]
    c.post(f"/clients/{client_id}/observations/{observation_id}/valider")

    # Une observation créée directement par le manager est déjà `VALIDEE` — jamais dans
    # l'écran "à valider" non plus.
    c.post(
        f"/clients/{client_id}/observations",
        json={
            "categorie": "defaut",
            "constate_le": "2026-09-01",
            "texte": "Saisie manager directe.",
            "tache_id": tache_id,
        },
    )

    reponse = c.get(f"/trajets/{trajet_id}/a-valider")
    assert reponse.status_code == 200
    assert reponse.json()["observations_client"] == []


def test_a_valider_isolation_entreprise(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    trajet_id, _, _ = _preparer_trajet_avec_tache(en_tant_que_responsable)
    assert (
        en_tant_que_autre_responsable.get(f"/trajets/{trajet_id}/a-valider").status_code == 404
    )


def test_lister_incidents_filtre_par_statut(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    c = en_tant_que_responsable
    camion_id = _creer_camion(c)
    en_tant_qu_employe.post(
        "/incidents",
        json={
            "categorie": "dommage",
            "constate_le": "2026-09-01T10:00:00Z",
            "texte": "Test.",
            "camion_id": camion_id,
        },
    )
    c.post(
        "/incidents",
        json={
            "categorie": "dommage",
            "constate_le": "2026-09-01T10:00:00Z",
            "texte": "Test manager.",
            "camion_id": camion_id,
        },
    )

    declarees = c.get("/incidents", params={"statut": "declaree"}).json()
    validees = c.get("/incidents", params={"statut": "validee"}).json()
    assert len(declarees) == 1
    assert len(validees) == 1


def test_lister_observations_et_incidents_filtres_par_trajet_id(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    c = en_tant_que_responsable
    trajet_id, tache_id, _ = _preparer_trajet_avec_tache(c)
    _, autre_tache_id, _ = _preparer_trajet_avec_tache(c, date_journee="2026-09-02")
    client_id = c.post("/clients", json={"nom": "Hughes SAS"}).json()["id"]

    en_tant_qu_employe.post(
        f"/clients/{client_id}/observations",
        json={
            "categorie": "defaut",
            "constate_le": "2026-09-01",
            "texte": "Sur ce trajet.",
            "tache_id": tache_id,
        },
    )
    en_tant_qu_employe.post(
        f"/clients/{client_id}/observations",
        json={
            "categorie": "defaut",
            "constate_le": "2026-09-01",
            "texte": "Sur l'autre trajet.",
            "tache_id": autre_tache_id,
        },
    )

    reponse = c.get(f"/clients/{client_id}/observations", params={"trajet_id": trajet_id})
    assert reponse.status_code == 200
    corps = reponse.json()
    assert len(corps) == 1
    assert corps[0]["texte"] == "Sur ce trajet."
