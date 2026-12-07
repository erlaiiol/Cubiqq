from __future__ import annotations

import io

from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader


def _png_valide() -> bytes:
    tampon = io.BytesIO()
    Image.new("RGB", (4, 4), color=(0, 0, 255)).save(tampon, format="PNG")
    return tampon.getvalue()


def _texte_pdf(contenu: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(contenu)).pages)


def _creer_produit(client: TestClient, nom: str, prix_vente_unitaire_eur: float = 1.0) -> str:
    reponse: str = client.post(
        "/produits",
        json={
            "nom": nom,
            "poids_unitaire_kg": 0.2,
            "longueur_cm": 8.0,
            "largeur_cm": 8.0,
            "hauteur_cm": 12.0,
            "stock_total": 200,
            "prix_achat_unitaire_eur": 0.0,
            "prix_vente_unitaire_eur": prix_vente_unitaire_eur,
        },
    ).json()["id"]
    return reponse


def _creer_bloc(client: TestClient, identifiant: str, composition: list[dict[str, object]]) -> str:
    reponse: str = client.post(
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
            "composition": composition,
        },
    ).json()["id"]
    return reponse


def _creer_camion(client: TestClient, nom: str = "CAMION-1") -> str:
    reponse: str = client.post(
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
    return reponse


def _construire_trajet_avec_depot_et_recuperation(
    client: TestClient,
) -> tuple[str, str, str]:
    """Un trajet à un seul arrêt portant à la fois un dépôt et une récupération — renvoie
    `(trajet_id, arret_id, camion_nom)`."""
    journee_id = client.post("/journees", json={"date": "2026-09-01"}).json()["id"]
    employe_id = client.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = client.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id = client.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    camion_nom = "CAMION-FICHE"
    camion_id = _creer_camion(client, camion_nom)
    arret_id = client.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Lyon Centre", "rang": 0}
    ).json()["id"]

    produit_verre = _creer_produit(client, "Verre romain", prix_vente_unitaire_eur=1.0)
    produit_assiette = _creer_produit(client, "Assiette fête", prix_vente_unitaire_eur=2.0)
    bloc_livre = _creer_bloc(
        client,
        "BLOC-LIVRE",
        [
            {"produit_id": produit_verre, "quantite": 36},
            {"produit_id": produit_assiette, "quantite": 24},
        ],
    )
    bloc_recupere = _creer_bloc(
        client, "BLOC-RECUPERE", [{"produit_id": produit_verre, "quantite": 12}]
    )

    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "chargement",
            "rang": 0,
            "camion_id": camion_id,
        },
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "depot",
            "rang": 1,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_livre],
        },
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "recuperation",
            "rang": 2,
            "camion_id": camion_id,
            "arret_id": arret_id,
            "bloc_ids": [bloc_recupere],
        },
    )
    client.post(
        "/taches",
        json={
            "trajet_id": trajet_id,
            "type_tache": "dechargement",
            "rang": 3,
            "camion_id": camion_id,
        },
    )
    return trajet_id, arret_id, camion_nom


def test_fiche_trajet_est_un_pdf_avec_arrets_et_camion(
    en_tant_que_responsable: TestClient,
) -> None:
    trajet_id, _, camion_nom = _construire_trajet_avec_depot_et_recuperation(
        en_tant_que_responsable
    )

    reponse = en_tant_que_responsable.get(f"/trajets/{trajet_id}/fiche-trajet.pdf")
    assert reponse.status_code == 200
    assert reponse.headers["content-type"] == "application/pdf"
    assert reponse.content.startswith(b"%PDF")

    texte = _texte_pdf(reponse.content)
    assert "Fiche trajet" in texte
    assert "Client Lyon Centre" in texte
    assert camion_nom in texte
    # bloc_livre (36 verres à 1 EUR + 24 assiettes à 2 EUR = 84) + bloc_recupere (12 verres à
    # 1 EUR = 12), blocs distincts donc jamais dédupliqués l'un avec l'autre : 96 EUR.
    assert "96.00 EUR" in texte


def test_fiche_client_contient_les_deux_sections_et_quantites_agregees(
    en_tant_que_responsable: TestClient,
) -> None:
    _, arret_id, _ = _construire_trajet_avec_depot_et_recuperation(en_tant_que_responsable)

    reponse = en_tant_que_responsable.get(f"/arrets/{arret_id}/fiche-client.pdf")
    assert reponse.status_code == 200
    assert reponse.headers["content-type"] == "application/pdf"

    texte = _texte_pdf(reponse.content)
    assert "Produits livrés" in texte
    assert "Produits récupérés" in texte
    assert "Verre romain" in texte
    assert "Assiette fête" in texte
    assert "bonne réception" in texte
    assert "bon enlèvement" in texte
    # 36 verres livrés (dépôt) — la quantité récupérée (12) est une section distincte, pas
    # sommée avec la livraison du même produit.
    assert "36" in texte
    assert "24" in texte
    assert "12" in texte
    # Dépôt : 36 verres à 1 EUR (36.00) + 24 assiettes à 2 EUR (48.00) = 84.00 EUR de total.
    # Récupération : 12 verres à 1 EUR = 12.00 EUR de total.
    assert "84.00 EUR" in texte
    assert "12.00 EUR" in texte


def test_fiche_client_sans_tache_indique_labsence_de_mouvement(
    en_tant_que_responsable: TestClient,
) -> None:
    journee_id = en_tant_que_responsable.post("/journees", json={"date": "2026-09-01"}).json()[
        "id"
    ]
    employe_id = en_tant_que_responsable.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = en_tant_que_responsable.post(
        "/missions",
        json={"nom": "Tournée", "journee_id": journee_id, "employe_ids": [employe_id]},
    ).json()["id"]
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Trajet A"}
    ).json()["id"]
    arret_id = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client sans tâche", "rang": 0}
    ).json()["id"]

    reponse = en_tant_que_responsable.get(f"/arrets/{arret_id}/fiche-client.pdf")
    assert reponse.status_code == 200
    texte = _texte_pdf(reponse.content)
    assert "Aucun dépôt ni récupération" in texte


def test_fiche_avec_logo_configure_integre_une_image(
    en_tant_que_responsable: TestClient,
) -> None:
    en_tant_que_responsable.put(
        "/entreprise/logo",
        files={"fichier": ("logo.png", _png_valide(), "image/png")},
    )
    trajet_id, arret_id, _ = _construire_trajet_avec_depot_et_recuperation(
        en_tant_que_responsable
    )

    fiche_trajet = en_tant_que_responsable.get(f"/trajets/{trajet_id}/fiche-trajet.pdf")
    fiche_client = en_tant_que_responsable.get(f"/arrets/{arret_id}/fiche-client.pdf")

    for contenu in (fiche_trajet.content, fiche_client.content):
        page = PdfReader(io.BytesIO(contenu)).pages[0]
        assert len(list(page.images)) >= 1


def test_fiche_sans_logo_ne_contient_aucune_image(en_tant_que_responsable: TestClient) -> None:
    trajet_id, _, _ = _construire_trajet_avec_depot_et_recuperation(en_tant_que_responsable)
    reponse = en_tant_que_responsable.get(f"/trajets/{trajet_id}/fiche-trajet.pdf")
    page = PdfReader(io.BytesIO(reponse.content)).pages[0]
    assert list(page.images) == []


def test_fiche_trajet_avec_tiret_cadratin_dans_le_nom_ne_plante_pas(
    en_tant_que_responsable: TestClient,
) -> None:
    """Régression : la police core "Helvetica" ne supporte pas le tiret cadratin "—"
    (`FPDFUnicodeEncodingException`, voir phase 19) — un nom de trajet/mission/arrêt saisi par
    l'utilisateur n'est jamais garanti d'en être exempt (contrairement aux séparateurs internes
    à `api/fiches_pdf.py`, déjà corrigés). `_texte_sur` doit sanitizer ces chaînes dynamiques
    elles aussi."""
    journee_id = en_tant_que_responsable.post("/journees", json={"date": "2026-09-01"}).json()[
        "id"
    ]
    employe_id = en_tant_que_responsable.post("/employes", json={"nom": "Alice"}).json()["id"]
    mission_id = en_tant_que_responsable.post(
        "/missions",
        json={
            "nom": "Marseille — aller-retour",
            "journee_id": journee_id,
            "employe_ids": [employe_id],
        },
    ).json()["id"]
    trajet_id = en_tant_que_responsable.post(
        "/trajets", json={"mission_id": mission_id, "nom": "Nice — tournée complète"}
    ).json()["id"]
    arret_id = en_tant_que_responsable.post(
        "/arrets", json={"trajet_id": trajet_id, "libelle": "Client Nice — Port", "rang": 0}
    ).json()["id"]

    reponse_trajet = en_tant_que_responsable.get(f"/trajets/{trajet_id}/fiche-trajet.pdf")
    assert reponse_trajet.status_code == 200, reponse_trajet.text
    assert reponse_trajet.content.startswith(b"%PDF")

    reponse_client = en_tant_que_responsable.get(f"/arrets/{arret_id}/fiche-client.pdf")
    assert reponse_client.status_code == 200, reponse_client.text
    assert reponse_client.content.startswith(b"%PDF")


def test_fiche_trajet_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get(
        "/trajets/00000000-0000-0000-0000-000000000000/fiche-trajet.pdf"
    )
    assert reponse.status_code == 404


def test_fiche_client_arret_inexistant_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.get(
        "/arrets/00000000-0000-0000-0000-000000000000/fiche-client.pdf"
    )
    assert reponse.status_code == 404
