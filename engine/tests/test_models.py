from __future__ import annotations

import pytest

from engine.models import (
    Bloc,
    Camion,
    Essieu,
    FixationContenu,
    ModeleInvalideError,
    TypeMobilite,
)


def _bloc(**overrides: object) -> Bloc:
    valeurs: dict[str, object] = {
        "id": "BLOC-1",
        "type_mobilite": TypeMobilite.CHARIOT_4_ROUES,
        "longueur_cm": 120.0,
        "largeur_cm": 80.0,
        "hauteur_cm": 100.0,
        "poids_kg": 250.0,
        "destination": "Lyon",
        "orientation_autorisee": True,
        "empilable": False,
        "fixation_contenu": FixationContenu.SANGLE,
    }
    valeurs.update(overrides)
    return Bloc(**valeurs)  # type: ignore[arg-type]


def _camion(**overrides: object) -> Camion:
    valeurs: dict[str, object] = {
        "id": "CAMION-1",
        "longueur_int_cm": 1000.0,
        "largeur_int_cm": 250.0,
        "hauteur_int_cm": 250.0,
        "largeur_porte_cm": 240.0,
        "hauteur_porte_cm": 240.0,
        "poids_max_kg": 10_000.0,
    }
    valeurs.update(overrides)
    return Camion(**valeurs)  # type: ignore[arg-type]


class TestBloc:
    def test_construction_valide(self) -> None:
        bloc = _bloc()
        assert bloc.id == "BLOC-1"
        assert bloc.type_mobilite is TypeMobilite.CHARIOT_4_ROUES
        assert bloc.fixation_contenu is FixationContenu.SANGLE

    def test_volume_calcule_automatiquement(self) -> None:
        bloc = _bloc(longueur_cm=100.0, largeur_cm=100.0, hauteur_cm=100.0)
        assert bloc.volume_m3 == pytest.approx(1.0)

    def test_volume_fourni_explicitement_est_conserve(self) -> None:
        bloc = _bloc(volume_m3=1.5)
        assert bloc.volume_m3 == 1.5

    def test_type_mobilite_porte_manuellement(self) -> None:
        bloc = _bloc(type_mobilite=TypeMobilite.PORTE_MANUELLEMENT)
        assert bloc.type_mobilite is TypeMobilite.PORTE_MANUELLEMENT

    def test_volume_fourni_nul_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _bloc(volume_m3=0.0)

    @pytest.mark.parametrize(
        "champ", ["longueur_cm", "largeur_cm", "hauteur_cm"]
    )
    def test_dimension_nulle_leve_une_erreur(self, champ: str) -> None:
        with pytest.raises(ModeleInvalideError):
            _bloc(**{champ: 0.0})

    @pytest.mark.parametrize(
        "champ", ["longueur_cm", "largeur_cm", "hauteur_cm"]
    )
    def test_dimension_negative_leve_une_erreur(self, champ: str) -> None:
        with pytest.raises(ModeleInvalideError):
            _bloc(**{champ: -10.0})

    def test_poids_negatif_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _bloc(poids_kg=-1.0)

    def test_poids_nul_est_accepte(self) -> None:
        bloc = _bloc(poids_kg=0.0)
        assert bloc.poids_kg == 0.0

    def test_id_vide_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _bloc(id="")

    def test_empilable_sans_charge_max_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _bloc(empilable=True, charge_max_supportee_kg=None)

    def test_empilable_avec_charge_max_est_accepte(self) -> None:
        bloc = _bloc(empilable=True, charge_max_supportee_kg=50.0)
        assert bloc.charge_max_supportee_kg == 50.0

    def test_charge_max_negative_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _bloc(empilable=True, charge_max_supportee_kg=-5.0)


class TestCamion:
    def test_construction_valide(self) -> None:
        camion = _camion()
        assert camion.id == "CAMION-1"

    def test_volume_utile_calcule_automatiquement(self) -> None:
        camion = _camion(
            longueur_int_cm=100.0, largeur_int_cm=100.0, hauteur_int_cm=100.0
        )
        assert camion.volume_utile_m3 == pytest.approx(1.0)

    def test_volume_utile_fourni_nul_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _camion(volume_utile_m3=0.0)

    @pytest.mark.parametrize(
        "champ",
        [
            "longueur_int_cm",
            "largeur_int_cm",
            "hauteur_int_cm",
            "largeur_porte_cm",
            "hauteur_porte_cm",
        ],
    )
    def test_dimension_nulle_leve_une_erreur(self, champ: str) -> None:
        with pytest.raises(ModeleInvalideError):
            _camion(**{champ: 0.0})

    def test_poids_max_nul_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _camion(poids_max_kg=0.0)

    def test_poids_max_negatif_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _camion(poids_max_kg=-100.0)

    def test_id_vide_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _camion(id="")

    def test_camion_sans_contrainte_particuliere_est_valide(self) -> None:
        camion = _camion()
        assert camion.contraintes == ()
        assert camion.contraintes_essieux == ()
        assert camion.essieux == ()

    def test_essieu_au_dela_de_la_longueur_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _camion(
                longueur_int_cm=500.0,
                essieux=(Essieu(position_cm=600.0, charge_max_kg=1000.0),),
            )

    def test_deux_essieux_a_la_meme_position_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            _camion(
                essieux=(
                    Essieu(position_cm=100.0, charge_max_kg=1000.0),
                    Essieu(position_cm=100.0, charge_max_kg=1000.0),
                )
            )

    def test_essieux_valides_sont_acceptes(self) -> None:
        camion = _camion(
            longueur_int_cm=500.0,
            essieux=(
                Essieu(position_cm=0.0, charge_max_kg=1000.0),
                Essieu(position_cm=500.0, charge_max_kg=1000.0),
            ),
        )
        assert len(camion.essieux) == 2


class TestEssieu:
    def test_position_negative_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            Essieu(position_cm=-1.0, charge_max_kg=1000.0)

    def test_charge_max_nulle_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            Essieu(position_cm=0.0, charge_max_kg=0.0)

    def test_charge_max_negative_leve_une_erreur(self) -> None:
        with pytest.raises(ModeleInvalideError):
            Essieu(position_cm=0.0, charge_max_kg=-100.0)

    def test_construction_valide(self) -> None:
        essieu = Essieu(position_cm=150.0, charge_max_kg=800.0)
        assert essieu.position_cm == 150.0
        assert essieu.charge_max_kg == 800.0
