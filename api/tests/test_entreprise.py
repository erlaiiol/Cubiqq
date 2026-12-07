from __future__ import annotations

import io

from fastapi.testclient import TestClient
from PIL import Image


def _png_valide(couleur: tuple[int, int, int] = (255, 0, 0)) -> bytes:
    tampon = io.BytesIO()
    Image.new("RGB", (2, 2), color=couleur).save(tampon, format="PNG")
    return tampon.getvalue()


def test_aucun_logo_configure_renvoie_404(en_tant_que_responsable: TestClient) -> None:
    assert en_tant_que_responsable.get("/entreprise/logo").status_code == 404


def test_responsable_peut_definir_un_logo(en_tant_que_responsable: TestClient) -> None:
    reponse = en_tant_que_responsable.put(
        "/entreprise/logo",
        files={"fichier": ("logo.png", _png_valide(), "image/png")},
    )
    assert reponse.status_code == 204

    lecture = en_tant_que_responsable.get("/entreprise/logo")
    assert lecture.status_code == 200
    assert lecture.headers["content-type"] == "image/png"
    assert lecture.content == _png_valide()


def test_employe_ne_peut_pas_definir_un_logo(en_tant_qu_employe: TestClient) -> None:
    reponse = en_tant_qu_employe.put(
        "/entreprise/logo",
        files={"fichier": ("logo.png", _png_valide(), "image/png")},
    )
    assert reponse.status_code == 403


def test_definir_un_logo_avec_un_type_non_supporte_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    reponse = en_tant_que_responsable.put(
        "/entreprise/logo",
        files={"fichier": ("logo.gif", b"GIF89a", "image/gif")},
    )
    assert reponse.status_code == 422


def test_definir_un_logo_dont_le_contenu_ne_correspond_pas_a_la_signature_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    """Le `content_type` déclaré par le client n'est jamais suffisant à lui seul (voir
    development-rules.md) — un octet arbitraire prétendant être un PNG doit être rejeté."""
    reponse = en_tant_que_responsable.put(
        "/entreprise/logo",
        files={"fichier": ("logo.png", b"pas un vrai png", "image/png")},
    )
    assert reponse.status_code == 422


def test_definir_un_logo_trop_volumineux_est_rejete(
    en_tant_que_responsable: TestClient,
) -> None:
    signature_png = b"\x89PNG\r\n\x1a\n"
    contenu_trop_gros = signature_png + b"\x00" * (2 * 1024 * 1024 + 1)
    reponse = en_tant_que_responsable.put(
        "/entreprise/logo",
        files={"fichier": ("logo.png", contenu_trop_gros, "image/png")},
    )
    assert reponse.status_code == 422


def test_remplacer_un_logo_existant(en_tant_que_responsable: TestClient) -> None:
    en_tant_que_responsable.put(
        "/entreprise/logo",
        files={"fichier": ("logo.png", _png_valide((255, 0, 0)), "image/png")},
    )
    en_tant_que_responsable.put(
        "/entreprise/logo",
        files={"fichier": ("logo.png", _png_valide((0, 255, 0)), "image/png")},
    )
    lecture = en_tant_que_responsable.get("/entreprise/logo")
    assert lecture.content == _png_valide((0, 255, 0))


def test_responsable_peut_supprimer_le_logo(en_tant_que_responsable: TestClient) -> None:
    en_tant_que_responsable.put(
        "/entreprise/logo",
        files={"fichier": ("logo.png", _png_valide(), "image/png")},
    )
    reponse = en_tant_que_responsable.delete("/entreprise/logo")
    assert reponse.status_code == 204
    assert en_tant_que_responsable.get("/entreprise/logo").status_code == 404


def test_employe_ne_peut_pas_supprimer_le_logo(en_tant_qu_employe: TestClient) -> None:
    assert en_tant_qu_employe.delete("/entreprise/logo").status_code == 403
