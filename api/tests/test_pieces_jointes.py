from __future__ import annotations

from typing import cast

import httpx
from fastapi.testclient import TestClient


def _png_valide() -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def _pdf_valide() -> bytes:
    return b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n" + b"\x00" * 16


def _creer_lieu(client: TestClient) -> str:
    lieu_id: str = client.post(
        "/lieux",
        json={"nom": "Entrepôt Nord", "adresse": "12 rue des Docks, Lyon"},
    ).json()["id"]
    return lieu_id


def _creer_observation_lieu(client: TestClient, lieu_id: str) -> str:
    observation_id: str = client.post(
        f"/lieux/{lieu_id}/observations",
        json={"categorie": "defaut", "constate_le": "2026-09-01", "texte": "Quai encombré."},
    ).json()["id"]
    return observation_id


def _uploader(
    client: TestClient,
    type_entite: str,
    entite_id: str,
    contenu: bytes | None = None,
    nom: str = "preuve.png",
    content_type: str = "image/png",
) -> httpx.Response:
    contenu = _png_valide() if contenu is None else contenu
    return cast(
        httpx.Response,
        client.post(
            "/pieces-jointes",
            data={"type_entite": type_entite, "entite_id": entite_id},
            files={"fichier": (nom, contenu, content_type)},
        ),
    )


def test_responsable_peut_joindre_une_photo_a_une_observation_lieu(
    en_tant_que_responsable: TestClient,
) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)

    reponse = _uploader(en_tant_que_responsable, "observation_lieu", observation_id)

    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["type_entite"] == "observation_lieu"
    assert corps["entite_id"] == observation_id
    assert corps["nom_fichier"] == "preuve.png"
    assert corps["type_mime"] == "image/png"
    assert corps["taille_octets"] == len(_png_valide())
    assert "contenu" not in corps


def test_employe_ne_peut_pas_joindre_de_fichier(en_tant_qu_employe: TestClient) -> None:
    reponse = _uploader(en_tant_qu_employe, "tache", "00000000-0000-0000-0000-000000000000")
    assert reponse.status_code == 403


def test_joindre_un_fichier_a_une_entite_inexistante_renvoie_404(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = _uploader(
        en_tant_que_responsable, "observation_lieu", "00000000-0000-0000-0000-000000000000"
    )
    assert reponse.status_code == 404


def test_pdf_valide_est_accepte(en_tant_que_responsable: TestClient) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)

    reponse = _uploader(
        en_tant_que_responsable,
        "observation_lieu",
        observation_id,
        contenu=_pdf_valide(),
        nom="constat.pdf",
        content_type="application/pdf",
    )

    assert reponse.status_code == 201
    assert reponse.json()["type_mime"] == "application/pdf"


def test_type_non_supporte_est_rejete(en_tant_que_responsable: TestClient) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)

    reponse = _uploader(
        en_tant_que_responsable,
        "observation_lieu",
        observation_id,
        contenu=b"GIF89a",
        nom="anim.gif",
        content_type="image/gif",
    )

    assert reponse.status_code == 422


def test_contenu_ne_correspondant_pas_a_la_signature_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)

    reponse = _uploader(
        en_tant_que_responsable,
        "observation_lieu",
        observation_id,
        contenu=b"pas une vraie image",
        content_type="image/png",
    )

    assert reponse.status_code == 422


def test_fichier_trop_volumineux_est_rejete(en_tant_que_responsable: TestClient) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)
    contenu_trop_gros = b"\x89PNG\r\n\x1a\n" + b"\x00" * (10 * 1024 * 1024 + 1)

    reponse = _uploader(
        en_tant_que_responsable, "observation_lieu", observation_id, contenu=contenu_trop_gros
    )

    assert reponse.status_code == 422


def test_lister_les_pieces_jointes_dune_entite(en_tant_que_responsable: TestClient) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)
    _uploader(en_tant_que_responsable, "observation_lieu", observation_id, nom="a.png")
    _uploader(en_tant_que_responsable, "observation_lieu", observation_id, nom="b.png")

    reponse = en_tant_que_responsable.get(
        "/pieces-jointes",
        params={"type_entite": "observation_lieu", "entite_id": observation_id},
    )

    assert reponse.status_code == 200
    noms = {piece["nom_fichier"] for piece in reponse.json()}
    assert noms == {"a.png", "b.png"}


def test_lire_le_contenu_dune_piece_jointe(en_tant_que_responsable: TestClient) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)
    piece_jointe_id = _uploader(
        en_tant_que_responsable, "observation_lieu", observation_id
    ).json()["id"]

    reponse = en_tant_que_responsable.get(f"/pieces-jointes/{piece_jointe_id}/contenu")

    assert reponse.status_code == 200
    assert reponse.headers["content-type"] == "image/png"
    assert reponse.content == _png_valide()


def test_responsable_peut_supprimer_une_piece_jointe(en_tant_que_responsable: TestClient) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)
    piece_jointe_id = _uploader(
        en_tant_que_responsable, "observation_lieu", observation_id
    ).json()["id"]

    reponse = en_tant_que_responsable.delete(f"/pieces-jointes/{piece_jointe_id}")

    assert reponse.status_code == 204
    relecture = en_tant_que_responsable.get(f"/pieces-jointes/{piece_jointe_id}/contenu")
    assert relecture.status_code == 404


def test_employe_ne_peut_pas_supprimer_une_piece_jointe(
    en_tant_que_responsable: TestClient, en_tant_qu_employe: TestClient
) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)
    piece_jointe_id = _uploader(
        en_tant_que_responsable, "observation_lieu", observation_id
    ).json()["id"]

    reponse = en_tant_qu_employe.delete(f"/pieces-jointes/{piece_jointe_id}")

    assert reponse.status_code == 403


def test_isolation_entreprise_sur_la_lecture_et_la_suppression(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)
    piece_jointe_id = _uploader(
        en_tant_que_responsable, "observation_lieu", observation_id
    ).json()["id"]

    assert (
        en_tant_que_autre_responsable.get(f"/pieces-jointes/{piece_jointe_id}/contenu").status_code
        == 404
    )
    assert (
        en_tant_que_autre_responsable.delete(f"/pieces-jointes/{piece_jointe_id}").status_code
        == 404
    )
    reponse_liste = en_tant_que_autre_responsable.get(
        "/pieces-jointes",
        params={"type_entite": "observation_lieu", "entite_id": observation_id},
    )
    assert reponse_liste.json() == []


def test_isolation_entreprise_empeche_de_joindre_a_une_entite_dune_autre_entreprise(
    en_tant_que_responsable: TestClient, en_tant_que_autre_responsable: TestClient
) -> None:
    lieu_id = _creer_lieu(en_tant_que_responsable)
    observation_id = _creer_observation_lieu(en_tant_que_responsable, lieu_id)

    reponse = _uploader(en_tant_que_autre_responsable, "observation_lieu", observation_id)

    assert reponse.status_code == 404
