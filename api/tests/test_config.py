from __future__ import annotations

import logging

import pytest

from api.config import JWT_SECRET_PAR_DEFAUT, Settings, avertir_si_secret_jwt_par_defaut


def _parametres(**overrides: object) -> Settings:
    valeurs: dict[str, object] = {"jwt_secret": JWT_SECRET_PAR_DEFAUT}
    valeurs.update(overrides)
    return Settings(**valeurs)  # type: ignore[arg-type]


def test_avertit_si_le_secret_par_defaut_est_utilise(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    with caplog.at_level(logging.WARNING, logger="cubiqq.api"):
        avertir_si_secret_jwt_par_defaut(_parametres())

    assert "secret JWT par défaut" in caplog.text
    assert "ATTENTION SÉCURITÉ" in capsys.readouterr().out


def test_ne_previent_pas_si_un_secret_personnalise_est_defini(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    with caplog.at_level(logging.WARNING, logger="cubiqq.api"):
        avertir_si_secret_jwt_par_defaut(_parametres(jwt_secret="un-secret-genere-aleatoirement"))

    assert caplog.text == ""
    assert capsys.readouterr().out == ""
