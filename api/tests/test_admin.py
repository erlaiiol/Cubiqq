from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from api.models import EntrepriseORM, Utilisateur


def test_admin_cree_une_entreprise_et_son_premier_compte(en_tant_qu_admin: TestClient) -> None:
    reponse = en_tant_qu_admin.post("/admin/entreprises", json={"nom": "Nouvelle Cliente"})
    assert reponse.status_code == 201
    corps = reponse.json()

    assert corps["entreprise"]["nom"] == "Nouvelle Cliente"
    assert corps["entreprise"]["actif"] is True
    assert corps["entreprise"]["nombre_comptes"] == 1

    identifiant = corps["premier_compte"]["identifiant"]
    mot_de_passe = corps["premier_compte"]["mot_de_passe"]
    assert identifiant and mot_de_passe

    connexion = en_tant_qu_admin.post(
        "/auth/connexion", data={"username": identifiant, "password": mot_de_passe}
    )
    assert connexion.status_code == 200
    assert connexion.json()["access_token"]


def test_responsable_ne_peut_pas_creer_une_entreprise(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.post("/admin/entreprises", json={"nom": "Peu importe"})
    assert reponse.status_code == 403


def test_employe_ne_peut_pas_creer_une_entreprise(en_tant_qu_employe: TestClient) -> None:
    reponse = en_tant_qu_employe.post("/admin/entreprises", json={"nom": "Peu importe"})
    assert reponse.status_code == 403


def test_admin_liste_les_entreprises(
    en_tant_qu_admin: TestClient, entreprise: EntrepriseORM
) -> None:
    reponse = en_tant_qu_admin.get("/admin/entreprises")
    assert reponse.status_code == 200
    noms = [entreprise_lue["nom"] for entreprise_lue in reponse.json()]
    assert "Acme Logistique" in noms


def test_responsable_ne_peut_pas_lister_les_entreprises(
    en_tant_que_responsable: TestClient,
) -> None:
    assert en_tant_que_responsable.get("/admin/entreprises").status_code == 403


def test_admin_desactive_puis_reactive_une_entreprise(
    en_tant_qu_admin: TestClient,
    en_tant_que_responsable: TestClient,
    entreprise: EntrepriseORM,
    responsable: tuple[Utilisateur, str],
) -> None:
    utilisateur, _ = responsable

    desactivation = en_tant_qu_admin.post(f"/admin/entreprises/{entreprise.id}/desactiver")
    assert desactivation.status_code == 204

    connexion = en_tant_qu_admin.post(
        "/auth/connexion", data={"username": utilisateur.email, "password": "mot-de-passe-test"}
    )
    assert connexion.status_code == 401

    reactivation = en_tant_qu_admin.post(f"/admin/entreprises/{entreprise.id}/reactiver")
    assert reactivation.status_code == 204

    connexion = en_tant_qu_admin.post(
        "/auth/connexion", data={"username": utilisateur.email, "password": "mot-de-passe-test"}
    )
    assert connexion.status_code == 200


def test_desactiver_une_entreprise_coupe_l_acces_de_tous_ses_comptes(
    en_tant_qu_admin: TestClient,
    entreprise: EntrepriseORM,
    responsable: tuple[Utilisateur, str],
    employe: tuple[Utilisateur, str],
) -> None:
    en_tant_qu_admin.post(f"/admin/entreprises/{entreprise.id}/desactiver")

    for utilisateur, _ in (responsable, employe):
        connexion = en_tant_qu_admin.post(
            "/auth/connexion",
            data={"username": utilisateur.email, "password": "mot-de-passe-test"},
        )
        assert connexion.status_code == 401


def test_desactiver_une_entreprise_inexistante_renvoie_404(en_tant_qu_admin: TestClient) -> None:
    reponse = en_tant_qu_admin.post(f"/admin/entreprises/{uuid.uuid4()}/desactiver")
    assert reponse.status_code == 404


def test_desactiver_une_entreprise_invalide_immediatement_les_jetons_deja_emis(
    en_tant_qu_admin: TestClient,
    en_tant_que_responsable: TestClient,
    entreprise: EntrepriseORM,
) -> None:
    """Voir docs/phase/phase-38-durcissement-multi-tenant-doc.md — trouvé en vérifiant que
    `test_desactiver_une_entreprise_coupe_l_acces_de_tous_ses_comptes` ci-dessus ne couvre en
    réalité qu'une nouvelle tentative de connexion, jamais un jeton déjà émis avant la
    désactivation : sans le garde-fou ajouté à `api/security.py::obtenir_utilisateur_courant`,
    ce jeton restait pleinement valide jusqu'à son expiration naturelle (12h par défaut)."""
    assert en_tant_que_responsable.get("/camions").status_code == 200

    en_tant_qu_admin.post(f"/admin/entreprises/{entreprise.id}/desactiver")

    assert en_tant_que_responsable.get("/camions").status_code == 401


def test_admin_ne_peut_pas_acceder_aux_ressources_tenant_scopees(
    en_tant_qu_admin: TestClient,
) -> None:
    """Garde-fou déjà posé par `api/tenant.py` en phase 24 — vérifié ici dans le contexte de
    la phase 25 pour s'assurer qu'un compte admin nouvellement outillé pour gérer les
    entreprises ne gagne aucun accès implicite à leurs données métier."""
    assert en_tant_qu_admin.get("/camions").status_code == 403
