from __future__ import annotations

import pytest

from engine.models import Bloc, Camion, FixationContenu, TypeMobilite
from engine.validation import (
    dimensions_utiles,
    orientations_possibles,
    porte_utile,
    tient_dans_camion,
    tient_en_dimensions,
    tient_en_poids,
    tient_en_volume,
    volume_utile_avec_marge,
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


class TestOrientationsPossibles:
    def test_bloc_non_orientable_renvoie_uniquement_l_orientation_d_origine(self) -> None:
        bloc = _bloc(
            longueur_cm=120.0, largeur_cm=80.0, hauteur_cm=100.0, orientation_autorisee=False
        )
        assert orientations_possibles(bloc) == ((120.0, 80.0, 100.0),)

    def test_bloc_orientable_renvoie_les_6_permutations(self) -> None:
        bloc = _bloc(
            longueur_cm=120.0, largeur_cm=80.0, hauteur_cm=100.0, orientation_autorisee=True
        )
        assert set(orientations_possibles(bloc)) == {
            (120.0, 80.0, 100.0),
            (120.0, 100.0, 80.0),
            (80.0, 120.0, 100.0),
            (80.0, 100.0, 120.0),
            (100.0, 120.0, 80.0),
            (100.0, 80.0, 120.0),
        }


class TestMargeDeSecurite:
    def test_dimensions_utiles_retire_la_marge_sur_chaque_axe(self) -> None:
        camion = _camion(longueur_int_cm=100.0, largeur_int_cm=100.0, hauteur_int_cm=100.0)
        assert dimensions_utiles(camion, marge_cm=2.0) == (98.0, 98.0, 98.0)

    def test_dimensions_utiles_ne_descend_pas_sous_zero(self) -> None:
        camion = _camion(longueur_int_cm=1.0, largeur_int_cm=100.0, hauteur_int_cm=100.0)
        assert dimensions_utiles(camion, marge_cm=5.0)[0] == 0.0

    def test_porte_utile_retire_la_marge(self) -> None:
        camion = _camion(largeur_porte_cm=100.0, hauteur_porte_cm=100.0)
        assert porte_utile(camion, marge_cm=2.0) == (98.0, 98.0)

    def test_volume_utile_avec_marge_applique_le_ratio(self) -> None:
        camion = _camion(volume_utile_m3=10.0)
        assert volume_utile_avec_marge(camion, marge_volume_ratio=0.9) == pytest.approx(9.0)

    def test_tient_en_dimensions_refuse_un_ajustement_exact_avec_la_marge_par_defaut(
        self,
    ) -> None:
        # Le bloc tient exactement (100 == 100) sans marge, mais plus une fois la marge
        # de sécurité par défaut appliquée — c'est précisément l'objet de cette marge.
        bloc = _bloc(
            longueur_cm=100.0, largeur_cm=100.0, hauteur_cm=100.0, orientation_autorisee=False
        )
        camion = _camion(longueur_int_cm=100.0, largeur_int_cm=100.0, hauteur_int_cm=100.0)
        assert tient_en_dimensions(bloc, camion) is False
        assert tient_en_dimensions(bloc, camion, marge_cm=0.0) is True


class TestTientEnDimensions:
    def test_bloc_plus_petit_que_le_camion_tient(self) -> None:
        assert tient_en_dimensions(_bloc(), _camion()) is True

    def test_bloc_trop_grand_ne_tient_pas(self) -> None:
        bloc = _bloc(longueur_cm=2000.0)
        assert tient_en_dimensions(bloc, _camion()) is False

    def test_bloc_orientable_tient_via_une_permutation(self) -> None:
        # Ne tient pas tel quel (largeur 300 > largeur intérieure 250 du camion),
        # mais tient une fois pivoté (longueur/largeur inversées).
        bloc = _bloc(
            longueur_cm=200.0, largeur_cm=300.0, hauteur_cm=100.0, orientation_autorisee=True
        )
        camion = _camion(longueur_int_cm=350.0, largeur_int_cm=250.0, hauteur_int_cm=150.0)
        assert tient_en_dimensions(bloc, camion) is True

    def test_bloc_non_orientable_ne_pivote_pas_meme_si_ca_tiendrait_pivote(self) -> None:
        bloc = _bloc(
            longueur_cm=200.0, largeur_cm=300.0, hauteur_cm=100.0, orientation_autorisee=False
        )
        camion = _camion(longueur_int_cm=350.0, largeur_int_cm=250.0, hauteur_int_cm=150.0)
        assert tient_en_dimensions(bloc, camion) is False


class TestTientEnVolume:
    def test_volume_inferieur_tient(self) -> None:
        bloc = _bloc(volume_m3=1.0)
        camion = _camion(volume_utile_m3=10.0)
        assert tient_en_volume(bloc, camion) is True

    def test_volume_superieur_ne_tient_pas(self) -> None:
        bloc = _bloc(volume_m3=20.0)
        camion = _camion(volume_utile_m3=10.0)
        assert tient_en_volume(bloc, camion) is False

    def test_volume_egal_tient_sans_marge_de_securite(self) -> None:
        bloc = _bloc(volume_m3=10.0)
        camion = _camion(volume_utile_m3=10.0)
        assert tient_en_volume(bloc, camion, marge_volume_ratio=1.0) is True


class TestTientEnPoids:
    def test_poids_inferieur_tient(self) -> None:
        bloc = _bloc(poids_kg=500.0)
        camion = _camion(poids_max_kg=1000.0)
        assert tient_en_poids(bloc, camion) is True

    def test_poids_superieur_ne_tient_pas(self) -> None:
        bloc = _bloc(poids_kg=2000.0)
        camion = _camion(poids_max_kg=1000.0)
        assert tient_en_poids(bloc, camion) is False


class TestTientDansCamion:
    def test_bloc_valide_sur_tous_les_criteres_tient(self) -> None:
        assert tient_dans_camion(_bloc(), _camion()) is True

    def test_bloc_trop_lourd_seul_ne_tient_pas(self) -> None:
        bloc = _bloc(poids_kg=50_000.0)
        assert tient_dans_camion(bloc, _camion()) is False

    def test_palette_trop_grande_ne_tient_pas(self) -> None:
        bloc = _bloc(
            type_mobilite=TypeMobilite.PALETTE,
            longueur_cm=1200.0,
            orientation_autorisee=False,
        )
        assert tient_dans_camion(bloc, _camion()) is False
