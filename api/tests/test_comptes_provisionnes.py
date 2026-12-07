from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.main import app
from api.models import EntrepriseORM, RoleUtilisateur, Utilisateur
from api.security import hacher_mot_de_passe


def test_responsable_cree_un_compte_provisionne(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/comptes-provisionnes", json={"libelle": "Intérimaire quai 3", "duree_expiration_jours": 1}
    )
    assert reponse.status_code == 201
    corps = reponse.json()

    assert corps["compte"]["libelle"] == "Intérimaire quai 3"
    assert corps["compte"]["statut"] == "actif"
    assert corps["compte"]["revoque_le"] is None

    secrets = corps["secrets"]
    identifiant, mot_de_passe = secrets["identifiant"], secrets["mot_de_passe"]
    lien = secrets["lien_connexion"]
    assert identifiant and mot_de_passe and lien.startswith("cubiqq://lien/")
    jeton = lien.removeprefix("cubiqq://lien/")

    connexion = en_tant_que_responsable.post(
        "/auth/connexion", data={"username": identifiant, "password": mot_de_passe}
    )
    assert connexion.status_code == 200

    connexion_par_lien = en_tant_que_responsable.post(f"/auth/lien/{jeton}")
    assert connexion_par_lien.status_code == 200
    assert connexion_par_lien.json()["access_token"]


def test_compte_provisionne_a_le_role_employe(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/comptes-provisionnes", json={"duree_expiration_jours": 90}
    )
    identifiant = reponse.json()["secrets"]["identifiant"]
    mot_de_passe = reponse.json()["secrets"]["mot_de_passe"]

    connexion = en_tant_que_responsable.post(
        "/auth/connexion", data={"username": identifiant, "password": mot_de_passe}
    )
    jeton_acces = connexion.json()["access_token"]

    profil = en_tant_que_responsable.get(
        "/auth/moi", headers={"Authorization": f"Bearer {jeton_acces}"}
    )
    assert profil.json()["role"] == "employe"


def test_lien_de_connexion_reutilisable(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(
        "/comptes-provisionnes", json={"duree_expiration_jours": 30}
    )
    jeton = reponse.json()["secrets"]["lien_connexion"].removeprefix("cubiqq://lien/")

    premiere = en_tant_que_responsable.post(f"/auth/lien/{jeton}")
    seconde = en_tant_que_responsable.post(f"/auth/lien/{jeton}")
    assert premiere.status_code == 200
    assert seconde.status_code == 200


def test_jeton_de_connexion_invalide_est_rejete(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/auth/lien/jeton-invalide-jamais-genere")
    assert reponse.status_code == 401


def test_employe_ne_peut_pas_creer_un_compte_provisionne(en_tant_qu_employe: TestClient) -> None:
    reponse = en_tant_qu_employe.post("/comptes-provisionnes", json={"duree_expiration_jours": 1})
    assert reponse.status_code == 403


def test_admin_ne_peut_pas_creer_un_compte_provisionne(en_tant_qu_admin: TestClient) -> None:
    reponse = en_tant_qu_admin.post("/comptes-provisionnes", json={"duree_expiration_jours": 1})
    assert reponse.status_code == 403


def test_liste_scopee_a_l_entreprise_du_manager(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    en_tant_que_responsable.post("/comptes-provisionnes", json={"duree_expiration_jours": 1})

    liste_meme_entreprise = en_tant_que_responsable.get("/comptes-provisionnes")
    assert liste_meme_entreprise.status_code == 200
    assert len(liste_meme_entreprise.json()) == 1

    liste_autre_entreprise = en_tant_que_autre_responsable.get("/comptes-provisionnes")
    assert liste_autre_entreprise.status_code == 200
    assert liste_autre_entreprise.json() == []


def test_revoquer_puis_reactiver_un_compte(en_tant_que_responsable: TestClient) -> None:
    creation = en_tant_que_responsable.post(
        "/comptes-provisionnes", json={"duree_expiration_jours": 1}
    )
    compte_id = creation.json()["compte"]["id"]
    identifiant = creation.json()["secrets"]["identifiant"]
    mot_de_passe = creation.json()["secrets"]["mot_de_passe"]

    revocation = en_tant_que_responsable.post(f"/comptes-provisionnes/{compte_id}/revoquer")
    assert revocation.status_code == 204

    liste = en_tant_que_responsable.get("/comptes-provisionnes").json()
    assert next(c for c in liste if c["id"] == compte_id)["statut"] == "revoque"

    connexion = en_tant_que_responsable.post(
        "/auth/connexion", data={"username": identifiant, "password": mot_de_passe}
    )
    assert connexion.status_code == 401

    reactivation = en_tant_que_responsable.post(f"/comptes-provisionnes/{compte_id}/reactiver")
    assert reactivation.status_code == 204

    connexion = en_tant_que_responsable.post(
        "/auth/connexion", data={"username": identifiant, "password": mot_de_passe}
    )
    assert connexion.status_code == 200


def test_revoquer_un_compte_invalide_immediatement_son_jeton_deja_emis(
    en_tant_que_responsable: TestClient,
) -> None:
    """Voir docs/phase/phase-38-durcissement-multi-tenant-doc.md — trouvé en vérifiant que
    `test_revoquer_puis_reactiver_un_compte` ci-dessus ne couvre en réalité qu'une nouvelle
    tentative de connexion, jamais un jeton déjà émis avant la révocation : sans le garde-fou
    ajouté à `api/security.py::obtenir_utilisateur_courant`, ce jeton restait pleinement valide
    jusqu'à son expiration naturelle (12h par défaut) — contredisant "révocable à tout moment"
    (voir parametres_screen.dart côté Flutter)."""
    creation = en_tant_que_responsable.post(
        "/comptes-provisionnes", json={"duree_expiration_jours": 1}
    )
    compte_id = creation.json()["compte"]["id"]
    identifiant = creation.json()["secrets"]["identifiant"]
    mot_de_passe = creation.json()["secrets"]["mot_de_passe"]

    connexion = en_tant_que_responsable.post(
        "/auth/connexion", data={"username": identifiant, "password": mot_de_passe}
    )
    assert connexion.status_code == 200
    jeton_employe = connexion.json()["access_token"]
    client_employe = TestClient(app)
    client_employe.headers["Authorization"] = f"Bearer {jeton_employe}"
    assert client_employe.get("/auth/moi").status_code == 200

    en_tant_que_responsable.post(f"/comptes-provisionnes/{compte_id}/revoquer")

    assert client_employe.get("/auth/moi").status_code == 401


def test_compte_expire_ne_peut_plus_se_connecter(
    db_session: Session, en_tant_que_responsable: TestClient, entreprise: EntrepriseORM
) -> None:
    identifiant = "employe-expire@comptes.cubiqq.fr"
    mot_de_passe = "peu-importe-1234"
    compte = Utilisateur(
        email=identifiant,
        mot_de_passe_hache=hacher_mot_de_passe(mot_de_passe),
        role=RoleUtilisateur.EMPLOYE,
        entreprise_id=entreprise.id,
        jeton_connexion_hache=hacher_mot_de_passe("jeton-peu-importe"),
        expire_le=datetime.now(UTC) - timedelta(minutes=1),
    )
    db_session.add(compte)
    db_session.flush()

    connexion = en_tant_que_responsable.post(
        "/auth/connexion", data={"username": identifiant, "password": mot_de_passe}
    )
    assert connexion.status_code == 401

    connexion_par_lien = en_tant_que_responsable.post("/auth/lien/jeton-peu-importe")
    assert connexion_par_lien.status_code == 401


def test_revoquer_un_compte_d_une_autre_entreprise_renvoie_404(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    creation = en_tant_que_responsable.post(
        "/comptes-provisionnes", json={"duree_expiration_jours": 1}
    )
    compte_id = creation.json()["compte"]["id"]

    reponse = en_tant_que_autre_responsable.post(f"/comptes-provisionnes/{compte_id}/revoquer")
    assert reponse.status_code == 404


def test_revoquer_un_compte_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post(f"/comptes-provisionnes/{uuid.uuid4()}/revoquer")
    assert reponse.status_code == 404


def test_le_compte_cree_est_rattache_a_l_entreprise_du_manager_authentifie(
    en_tant_que_responsable: TestClient, entreprise: EntrepriseORM, db_session: Session
) -> None:
    creation = en_tant_que_responsable.post(
        "/comptes-provisionnes", json={"duree_expiration_jours": 1}
    )
    compte_id = uuid.UUID(creation.json()["compte"]["id"])
    compte = db_session.get(Utilisateur, compte_id)
    assert compte is not None
    assert compte.entreprise_id == entreprise.id


def test_le_mot_de_passe_et_le_jeton_ne_sont_jamais_renvoyes_apres_coup(
    en_tant_que_responsable: TestClient,
) -> None:
    en_tant_que_responsable.post("/comptes-provisionnes", json={"duree_expiration_jours": 1})
    liste = en_tant_que_responsable.get("/comptes-provisionnes").json()
    for compte in liste:
        assert "mot_de_passe" not in compte
        assert "jeton_connexion_hache" not in compte
        assert "jeton" not in compte
