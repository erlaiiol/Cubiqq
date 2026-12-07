from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.models import EntrepriseORM, RoleUtilisateur, Utilisateur
from api.security import hacher_mot_de_passe


def test_inscription_libre_service_n_existe_pas(client: TestClient) -> None:
    """Voir phase 12 : pas d'inscription publique — un compte responsable logistique donne un
    accès complet en écriture, seul `scripts/creer_utilisateur.py` en crée.
    """
    reponse = client.post(
        "/auth/inscription",
        json={"email": "quiconque@acme-logistique.fr", "mot_de_passe": "un-mot-de-passe-solide"},
    )
    assert reponse.status_code == 404


def test_connexion_avec_un_compte_existant(
    client: TestClient, db_session: Session, entreprise: EntrepriseORM
) -> None:
    db_session.add(
        Utilisateur(
            email="camille@acme-logistique.fr",
            mot_de_passe_hache=hacher_mot_de_passe("un-mot-de-passe-solide"),
            role=RoleUtilisateur.EMPLOYE,
            entreprise_id=entreprise.id,
        )
    )
    db_session.flush()

    reponse = client.post(
        "/auth/connexion",
        data={"username": "camille@acme-logistique.fr", "password": "un-mot-de-passe-solide"},
    )
    assert reponse.status_code == 200
    assert reponse.json()["token_type"] == "bearer"
    assert reponse.json()["access_token"]


def test_connexion_mot_de_passe_incorrect(
    client: TestClient, db_session: Session, entreprise: EntrepriseORM
) -> None:
    db_session.add(
        Utilisateur(
            email="test@acme-logistique.fr",
            mot_de_passe_hache=hacher_mot_de_passe("le-bon-mot-de-passe"),
            role=RoleUtilisateur.EMPLOYE,
            entreprise_id=entreprise.id,
        )
    )
    db_session.flush()

    reponse = client.post(
        "/auth/connexion", data={"username": "test@acme-logistique.fr", "password": "mauvais"}
    )
    assert reponse.status_code == 401


def test_connexion_email_inconnu(client: TestClient) -> None:
    reponse = client.post(
        "/auth/connexion",
        data={"username": "inconnu@acme-logistique.fr", "password": "peu-importe"},
    )
    assert reponse.status_code == 401


def test_endpoint_protege_sans_jeton_est_refuse(client: TestClient) -> None:
    assert client.get("/camions").status_code == 401


def test_endpoint_protege_avec_jeton_invalide_est_refuse(client: TestClient) -> None:
    client.headers["Authorization"] = "Bearer ceci-nest-pas-un-jeton-valide"
    assert client.get("/camions").status_code == 401


def test_lire_son_propre_profil(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get("/auth/moi")
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["marge_cm"] is None
    assert corps["marge_volume_ratio"] is None


def test_personnaliser_puis_reinitialiser_la_marge(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.put(
        "/auth/moi/preferences", json={"marge_cm": 5.0, "marge_volume_ratio": 0.9}
    )
    assert reponse.status_code == 200
    assert reponse.json()["marge_cm"] == 5.0
    assert reponse.json()["marge_volume_ratio"] == 0.9

    reponse = en_tant_que_responsable.get("/auth/moi")
    assert reponse.json()["marge_cm"] == 5.0

    reponse = en_tant_que_responsable.put("/auth/moi/preferences", json={})
    assert reponse.json()["marge_cm"] is None
    assert reponse.json()["marge_volume_ratio"] is None


def test_jeton_valide_pour_un_utilisateur_supprime_est_refuse(
    client: TestClient, responsable: tuple[Utilisateur, str], db_session: Session
) -> None:
    utilisateur, jeton = responsable
    db_session.delete(utilisateur)
    db_session.flush()

    client.headers["Authorization"] = f"Bearer {jeton}"
    assert client.get("/camions").status_code == 401
