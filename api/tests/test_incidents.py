"""Voir [phase 34](../../docs/phase/phase-34-journal-incidents-operationnels.md) — journal
d'incidents opérationnels, symétrique du journal d'observations Client/Lieu (phase 28) côté
exécution (Mission/Trajet/Tâche/Camion/Bloc).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import IncidentOperationnelORM


def _creer_camion(client: TestClient, nom: str = "CAMION-INC") -> str:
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


def _creer_bloc(client: TestClient, identifiant: str = "BLOC-INC") -> str:
    bloc_id: str = client.post(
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
        },
    ).json()["id"]
    return bloc_id


def _creer_mission_et_trajet(client: TestClient) -> tuple[str, str]:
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


def _creer_tache(client: TestClient, trajet_id: str, camion_id: str) -> str:
    tache_id: str = client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    ).json()["id"]
    return tache_id


def _payload_incident(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "categorie": "retard",
        "constate_le": "2026-09-01T10:00:00Z",
        "texte": "Retard de 30 minutes, circulation dense.",
    }
    payload.update(overrides)
    return payload


def test_responsable_peut_creer_un_incident_rattache_a_une_mission(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    mission_id, _ = _creer_mission_et_trajet(c)

    reponse = c.post("/incidents", json=_payload_incident(mission_id=mission_id))

    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["mission_id"] == mission_id
    assert corps["trajet_id"] is None
    assert corps["categorie"] == "retard"


def test_incident_rattache_a_un_camion(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    camion_id = _creer_camion(c)

    reponse = c.post(
        "/incidents",
        json=_payload_incident(
            categorie="dommage", camion_id=camion_id, cout_estime_eur=250.0
        ),
    )

    assert reponse.status_code == 201
    assert reponse.json()["camion_id"] == camion_id
    assert reponse.json()["cout_estime_eur"] == 250.0


def test_incident_rattache_a_un_bloc(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    bloc_id = _creer_bloc(c)

    reponse = c.post(
        "/incidents", json=_payload_incident(categorie="dommage", bloc_id=bloc_id)
    )

    assert reponse.status_code == 201
    assert reponse.json()["bloc_id"] == bloc_id


def test_incident_sans_aucun_rattachement_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/incidents", json=_payload_incident())
    assert reponse.status_code == 422


def test_incident_rattache_a_deux_entites_est_rejete(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    mission_id, trajet_id = _creer_mission_et_trajet(c)

    reponse = c.post(
        "/incidents",
        json=_payload_incident(mission_id=mission_id, trajet_id=trajet_id),
    )

    assert reponse.status_code == 422


def test_incident_rattache_a_une_entite_inexistante_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.post(
        "/incidents",
        json=_payload_incident(camion_id="00000000-0000-0000-0000-000000000000"),
    )
    assert reponse.status_code == 404


def test_employe_peut_creer_un_incident_declare(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    """Voir [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md) — ouverture
    ciblée au rôle `EMPLOYE` pour la capture terrain (PUT/DELETE/restaurer restent réservés au
    responsable logistique, inchangés)."""
    camion_id = _creer_camion(en_tant_que_responsable)
    reponse = en_tant_qu_employe.post(
        "/incidents", json=_payload_incident(camion_id=camion_id)
    )
    assert reponse.status_code == 201
    assert reponse.json()["statut"] == "declaree"


def test_responsable_creant_un_incident_est_valide_demblee(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    camion_id = _creer_camion(c)
    reponse = c.post("/incidents", json=_payload_incident(camion_id=camion_id))
    assert reponse.status_code == 201
    assert reponse.json()["statut"] == "validee"


def test_employe_ne_peut_pas_modifier_ni_supprimer_ni_valider_un_incident(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    incident_id = en_tant_qu_employe.post(
        "/incidents", json=_payload_incident(camion_id=camion_id)
    ).json()["id"]

    assert (
        en_tant_qu_employe.put(
            f"/incidents/{incident_id}", json=_payload_incident(camion_id=camion_id)
        ).status_code
        == 403
    )
    assert en_tant_qu_employe.delete(f"/incidents/{incident_id}").status_code == 403
    assert en_tant_qu_employe.post(f"/incidents/{incident_id}/valider").status_code == 403
    assert (
        en_tant_qu_employe.post(f"/incidents/{incident_id}/rejeter", json={}).status_code == 403
    )


def test_responsable_peut_valider_et_rejeter_un_incident(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    c = en_tant_que_responsable
    camion_id = _creer_camion(c)
    incident_id = en_tant_qu_employe.post(
        "/incidents", json=_payload_incident(camion_id=camion_id)
    ).json()["id"]

    reponse = c.post(f"/incidents/{incident_id}/valider")
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "validee"
    assert c.post(f"/incidents/{incident_id}/valider").status_code == 409

    incident_id_2 = en_tant_qu_employe.post(
        "/incidents", json=_payload_incident(camion_id=camion_id)
    ).json()["id"]
    reponse = c.post(
        f"/incidents/{incident_id_2}/rejeter", json={"commentaire_rejet": "Doublon."}
    )
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "rejetee"
    assert reponse.json()["commentaire_rejet"] == "Doublon."
    # Rejeté = trace permanente, toujours consultable (pas de corbeille).
    assert c.get(f"/incidents/{incident_id_2}").status_code == 200


def test_incident_declare_naffecte_pas_encore_la_marge(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    c = en_tant_que_responsable
    _, trajet_id = _creer_mission_et_trajet(c)
    marge_avant = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]

    en_tant_qu_employe.post(
        "/incidents",
        json=_payload_incident(trajet_id=trajet_id, cout_estime_eur=40.0),
    )

    marge_apres = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]
    assert marge_apres == marge_avant


def test_incident_declare_rejete_naffecte_jamais_la_marge(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    c = en_tant_que_responsable
    _, trajet_id = _creer_mission_et_trajet(c)
    marge_avant = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]

    incident_id = en_tant_qu_employe.post(
        "/incidents",
        json=_payload_incident(trajet_id=trajet_id, cout_estime_eur=40.0),
    ).json()["id"]
    c.post(f"/incidents/{incident_id}/rejeter", json={})

    marge_apres = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]
    assert marge_apres == marge_avant


def test_employe_peut_lire_les_incidents(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    en_tant_que_responsable.post("/incidents", json=_payload_incident(camion_id=camion_id))

    reponse = en_tant_qu_employe.get("/incidents", params={"camion_id": camion_id})
    assert reponse.status_code == 200
    assert len(reponse.json()) == 1


def test_lister_les_incidents_filtres_par_entite(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    camion_a = _creer_camion(c, "CAMION-A")
    camion_b = _creer_camion(c, "CAMION-B")
    c.post("/incidents", json=_payload_incident(camion_id=camion_a))
    c.post("/incidents", json=_payload_incident(camion_id=camion_b))

    reponse = c.get("/incidents", params={"camion_id": camion_a})

    assert reponse.status_code == 200
    corps = reponse.json()
    assert len(corps) == 1
    assert corps[0]["camion_id"] == camion_a


def test_modifier_un_incident(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    camion_id = _creer_camion(c)
    incident_id = c.post(
        "/incidents", json=_payload_incident(camion_id=camion_id)
    ).json()["id"]

    reponse = c.put(
        f"/incidents/{incident_id}",
        json=_payload_incident(
            categorie="dommage", camion_id=camion_id, cout_estime_eur=99.0, texte="Pare-choc rayé."
        ),
    )

    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["categorie"] == "dommage"
    assert corps["cout_estime_eur"] == 99.0
    assert corps["texte"] == "Pare-choc rayé."


def test_mettre_a_la_corbeille_et_restaurer_un_incident(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    camion_id = _creer_camion(c)
    incident_id = c.post(
        "/incidents", json=_payload_incident(camion_id=camion_id)
    ).json()["id"]

    reponse = c.delete(f"/incidents/{incident_id}")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is not None
    assert c.get("/incidents", params={"camion_id": camion_id}).json() == []
    assert len(c.get("/incidents", params={"camion_id": camion_id, "corbeille": True}).json()) == 1

    reponse = c.post(f"/incidents/{incident_id}/restaurer")
    assert reponse.status_code == 200
    assert reponse.json()["supprime_le"] is None


def test_restaurer_un_incident_apres_delai_expire_renvoie_410(
    en_tant_que_responsable: TestClient, db_session: Session
) -> None:
    c = en_tant_que_responsable
    camion_id = _creer_camion(c)
    incident_id = c.post(
        "/incidents", json=_payload_incident(camion_id=camion_id)
    ).json()["id"]
    c.delete(f"/incidents/{incident_id}")

    incident = db_session.get(IncidentOperationnelORM, incident_id)
    assert incident is not None
    incident.supprime_le = datetime.now(UTC) - timedelta(days=8)
    db_session.commit()

    reponse = c.post(f"/incidents/{incident_id}/restaurer")
    assert reponse.status_code == 410


def test_isolation_entreprise_sur_les_incidents(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    camion_id = _creer_camion(en_tant_que_responsable)
    incident_id = en_tant_que_responsable.post(
        "/incidents", json=_payload_incident(camion_id=camion_id)
    ).json()["id"]

    assert en_tant_que_autre_responsable.get(f"/incidents/{incident_id}").status_code == 404
    assert (
        en_tant_que_autre_responsable.put(
            f"/incidents/{incident_id}", json=_payload_incident(camion_id=camion_id)
        ).status_code
        == 404
    )
    assert en_tant_que_autre_responsable.delete(f"/incidents/{incident_id}").status_code == 404
    assert en_tant_que_autre_responsable.get("/incidents").json() == []


def test_isolation_entreprise_empeche_de_rattacher_a_un_camion_dune_autre_entreprise(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    camion_id = en_tant_que_responsable.post(
        "/camions",
        json={
            "nom": "CAMION-A",
            "longueur_int_cm": 1000.0,
            "largeur_int_cm": 250.0,
            "hauteur_int_cm": 250.0,
            "largeur_porte_cm": 240.0,
            "hauteur_porte_cm": 240.0,
            "poids_max_kg": 10_000.0,
        },
    ).json()["id"]

    reponse = en_tant_que_autre_responsable.post(
        "/incidents", json=_payload_incident(camion_id=camion_id)
    )
    assert reponse.status_code == 404


def test_incident_sur_trajet_ou_tache_alimente_la_marge_du_trajet(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir la Definition of Done de la phase 34 — `cout_estime_eur` est repris par
    `api/marge.py` (phase 32) pour un incident rattaché au trajet ou à une de ses tâches."""
    c = en_tant_que_responsable
    _, trajet_id = _creer_mission_et_trajet(c)
    camion_id = _creer_camion(c)
    tache_id = _creer_tache(c, trajet_id, camion_id)

    marge_avant = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]

    c.post("/incidents", json=_payload_incident(trajet_id=trajet_id, cout_estime_eur=40.0))
    c.post(
        "/incidents",
        json=_payload_incident(categorie="dommage", tache_id=tache_id, cout_estime_eur=60.0),
    )

    marge_apres = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]
    assert marge_apres == marge_avant - 100.0


def test_incident_sur_mission_alimente_sa_marge(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    mission_id, _ = _creer_mission_et_trajet(c)

    marge_avant = c.get(f"/missions/{mission_id}").json()["marge_totale_eur"]
    c.post("/incidents", json=_payload_incident(mission_id=mission_id, cout_estime_eur=75.0))
    marge_apres = c.get(f"/missions/{mission_id}").json()["marge_totale_eur"]

    assert marge_apres == marge_avant - 75.0


def test_incident_sur_camion_ou_bloc_nest_pas_repris_par_la_marge(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir `api/marge.py::cout_incidents_trajet` — un Camion/Bloc n'appartient pas à un
    trajet unique, l'y inclure inventerait une clé de répartition arbitraire."""
    c = en_tant_que_responsable
    _, trajet_id = _creer_mission_et_trajet(c)
    camion_id = _creer_camion(c)
    bloc_id = _creer_bloc(c)

    marge_avant = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]
    c.post(
        "/incidents",
        json=_payload_incident(categorie="dommage", camion_id=camion_id, cout_estime_eur=500.0),
    )
    c.post(
        "/incidents",
        json=_payload_incident(categorie="dommage", bloc_id=bloc_id, cout_estime_eur=500.0),
    )

    marge_apres = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]
    assert marge_apres == marge_avant


def test_incident_supprime_nest_plus_repris_par_la_marge(
    en_tant_que_responsable: TestClient,
) -> None:
    c = en_tant_que_responsable
    _, trajet_id = _creer_mission_et_trajet(c)
    incident_id = c.post(
        "/incidents", json=_payload_incident(trajet_id=trajet_id, cout_estime_eur=40.0)
    ).json()["id"]
    marge_avant_suppression = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]

    c.delete(f"/incidents/{incident_id}")

    marge_apres_suppression = c.get(f"/trajets/{trajet_id}").json()["marge_totale_eur"]
    assert marge_apres_suppression == marge_avant_suppression + 40.0


def test_peut_joindre_une_piece_jointe_a_un_incident(en_tant_que_responsable: TestClient) -> None:
    c = en_tant_que_responsable
    camion_id = _creer_camion(c)
    incident_id = c.post(
        "/incidents", json=_payload_incident(categorie="dommage", camion_id=camion_id)
    ).json()["id"]

    reponse = c.post(
        "/pieces-jointes",
        data={"type_entite": "incident", "entite_id": incident_id},
        files={"fichier": ("dommage.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 16, "image/png")},
    )

    assert reponse.status_code == 201
    assert reponse.json()["type_entite"] == "incident"
