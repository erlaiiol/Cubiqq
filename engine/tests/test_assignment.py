from __future__ import annotations

from engine.assignment import (
    Alerte,
    TypeAlerte,
    affecter_blocs,
    verifier_affectation,
)
from engine.models import Bloc, Camion, FixationContenu, TypeMobilite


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


class TestAffecterBlocs:
    def test_affectation_triviale_un_bloc_un_camion(self) -> None:
        bloc = _bloc()
        camion = _camion()
        resultat = affecter_blocs([bloc], [camion])

        assert resultat.faisable is True
        assert resultat.affectation == {"BLOC-1": "CAMION-1"}
        assert resultat.blocs_non_affectes == ()
        assert resultat.alertes == ()

    def test_flotte_insuffisante_en_volume(self) -> None:
        # Deux blocs volumineux, un seul petit camion : le second bloc ne peut pas être affecté.
        bloc_1 = _bloc(id="BLOC-1", longueur_cm=900.0, largeur_cm=240.0, hauteur_cm=240.0)
        bloc_2 = _bloc(id="BLOC-2", longueur_cm=900.0, largeur_cm=240.0, hauteur_cm=240.0)
        camion = _camion(longueur_int_cm=1000.0, largeur_int_cm=250.0, hauteur_int_cm=250.0)

        resultat = affecter_blocs([bloc_1, bloc_2], [camion])

        assert resultat.faisable is False
        assert resultat.affectation == {"BLOC-1": "CAMION-1"}
        assert resultat.blocs_non_affectes == ("BLOC-2",)
        assert resultat.alertes == (
            Alerte(
                type=TypeAlerte.BLOC_NON_AFFECTE,
                message=(
                    "Le bloc BLOC-2 tiendrait dimensionnellement dans au moins un "
                    "camion de la flotte, mais aucune capacité poids/volume restante "
                    "n'est suffisante."
                ),
                bloc_id="BLOC-2",
            ),
        )

    def test_bloc_surdimensionne_pour_tous_les_camions_disponibles(self) -> None:
        bloc = _bloc(longueur_cm=2000.0, orientation_autorisee=False)
        camion = _camion()

        resultat = affecter_blocs([bloc], [camion])

        assert resultat.faisable is False
        assert resultat.affectation == {}
        assert resultat.blocs_non_affectes == ("BLOC-1",)
        assert resultat.alertes == (
            Alerte(
                type=TypeAlerte.BLOC_TROP_GRAND,
                message=(
                    "Le bloc BLOC-1 ne tient dimensionnellement dans aucun camion "
                    "de la flotte, même vide."
                ),
                bloc_id="BLOC-1",
            ),
        )

    def test_egalite_de_charge_choisit_le_premier_camion_de_la_liste(self) -> None:
        bloc = _bloc()
        camion_a = _camion(id="CAMION-A")
        camion_b = _camion(id="CAMION-B")

        resultat = affecter_blocs([bloc], [camion_a, camion_b])

        assert resultat.affectation == {"BLOC-1": "CAMION-A"}

    def test_tri_decroissant_privilegie_le_bloc_le_plus_volumineux(self) -> None:
        # Le camion ne peut contenir qu'un seul des deux blocs (poids max) :
        # le plus volumineux doit être affecté en priorité, quel que soit l'ordre d'entrée.
        petit = _bloc(
            id="PETIT", longueur_cm=50.0, largeur_cm=50.0, hauteur_cm=50.0, poids_kg=10.0
        )
        gros = _bloc(
            id="GROS", longueur_cm=200.0, largeur_cm=100.0, hauteur_cm=100.0, poids_kg=10.0
        )
        camion = _camion(poids_max_kg=15.0)

        resultat = affecter_blocs([petit, gros], [camion])

        assert resultat.affectation == {"GROS": "CAMION-1"}
        assert resultat.blocs_non_affectes == ("PETIT",)

    def test_aucun_camion_disponible(self) -> None:
        resultat = affecter_blocs([_bloc()], [])

        assert resultat.faisable is False
        assert resultat.blocs_non_affectes == ("BLOC-1",)
        assert resultat.alertes[0].type is TypeAlerte.BLOC_TROP_GRAND

    def test_aucun_bloc_a_affecter(self) -> None:
        resultat = affecter_blocs([], [_camion()])

        assert resultat.faisable is True
        assert resultat.affectation == {}
        assert resultat.blocs_non_affectes == ()

    def test_minimise_le_nombre_de_camions_utilises(self) -> None:
        # Le grand camion est volontairement passé en second : sans tri des camions par
        # capacité décroissante, le petit camion (essayé en premier) aurait absorbé un bloc,
        # forçant à utiliser les deux camions au lieu d'un seul.
        petit_camion = _camion(
            id="PETIT", longueur_int_cm=110.0, largeur_int_cm=110.0, hauteur_int_cm=110.0
        )
        grand_camion = _camion(
            id="GRAND", longueur_int_cm=400.0, largeur_int_cm=250.0, hauteur_int_cm=250.0
        )
        blocs = [
            _bloc(
                id=f"B{i}",
                longueur_cm=100.0,
                largeur_cm=100.0,
                hauteur_cm=100.0,
                poids_kg=50.0,
                orientation_autorisee=True,
            )
            for i in range(3)
        ]

        resultat = affecter_blocs(blocs, [petit_camion, grand_camion])

        assert resultat.faisable is True
        assert resultat.camions_utilises == frozenset({"GRAND"})

    def test_camions_utilises_reflete_plusieurs_camions_si_necessaire(self) -> None:
        bloc_1 = _bloc(id="BLOC-1", longueur_cm=900.0, largeur_cm=240.0, hauteur_cm=240.0)
        bloc_2 = _bloc(id="BLOC-2", longueur_cm=900.0, largeur_cm=240.0, hauteur_cm=240.0)
        camion_1 = _camion(id="CAMION-1")
        camion_2 = _camion(id="CAMION-2")

        resultat = affecter_blocs([bloc_1, bloc_2], [camion_1, camion_2])

        assert resultat.faisable is True
        assert resultat.camions_utilises == frozenset({"CAMION-1", "CAMION-2"})


class TestMargeDeSecurite:
    def test_affecter_blocs_refuse_un_ajustement_exact_avec_la_marge_par_defaut(self) -> None:
        bloc = _bloc(
            longueur_cm=100.0, largeur_cm=100.0, hauteur_cm=100.0, orientation_autorisee=False
        )
        camion = _camion(longueur_int_cm=100.0, largeur_int_cm=100.0, hauteur_int_cm=100.0)

        resultat_avec_marge = affecter_blocs([bloc], [camion])
        resultat_sans_marge = affecter_blocs(
            [bloc], [camion], marge_cm=0.0, marge_volume_ratio=1.0
        )

        assert resultat_avec_marge.faisable is False
        assert resultat_sans_marge.faisable is True

    def test_verifier_affectation_refuse_une_surcharge_volume_uniquement_due_a_la_marge(
        self,
    ) -> None:
        bloc = _bloc(volume_m3=9.8)
        camion = _camion(volume_utile_m3=10.0)

        resultat_avec_marge = verifier_affectation({"BLOC-1": "CAMION-1"}, [bloc], [camion])
        resultat_sans_marge = verifier_affectation(
            {"BLOC-1": "CAMION-1"}, [bloc], [camion], marge_volume_ratio=1.0
        )

        assert resultat_avec_marge.faisable is False
        assert resultat_sans_marge.faisable is True


class TestVerifierAffectation:
    def test_affectation_fournie_valide(self) -> None:
        bloc = _bloc()
        camion = _camion()

        resultat = verifier_affectation({"BLOC-1": "CAMION-1"}, [bloc], [camion])

        assert resultat.faisable is True
        assert resultat.alertes == ()
        assert resultat.blocs_non_affectes == ()

    def test_detecte_surcharge_poids(self) -> None:
        bloc_1 = _bloc(id="BLOC-1", poids_kg=6_000.0)
        bloc_2 = _bloc(id="BLOC-2", poids_kg=6_000.0)
        camion = _camion(poids_max_kg=10_000.0)

        resultat = verifier_affectation(
            {"BLOC-1": "CAMION-1", "BLOC-2": "CAMION-1"}, [bloc_1, bloc_2], [camion]
        )

        assert resultat.faisable is False
        assert any(a.type is TypeAlerte.CAMION_SURCHARGE_POIDS for a in resultat.alertes)

    def test_detecte_surcharge_volume(self) -> None:
        bloc_1 = _bloc(id="BLOC-1", volume_m3=6.0)
        bloc_2 = _bloc(id="BLOC-2", volume_m3=6.0)
        camion = _camion(volume_utile_m3=10.0)

        resultat = verifier_affectation(
            {"BLOC-1": "CAMION-1", "BLOC-2": "CAMION-1"}, [bloc_1, bloc_2], [camion]
        )

        assert resultat.faisable is False
        assert any(a.type is TypeAlerte.CAMION_SURCHARGE_VOLUME for a in resultat.alertes)

    def test_detecte_bloc_inconnu(self) -> None:
        camion = _camion()

        resultat = verifier_affectation({"INCONNU": "CAMION-1"}, [], [camion])

        assert resultat.faisable is False
        assert resultat.alertes == (
            Alerte(
                type=TypeAlerte.BLOC_INCONNU,
                message="Le bloc INCONNU référencé dans l'affectation est inconnu.",
                bloc_id="INCONNU",
            ),
        )

    def test_detecte_camion_inconnu(self) -> None:
        bloc = _bloc()

        resultat = verifier_affectation({"BLOC-1": "INCONNU"}, [bloc], [])

        assert resultat.faisable is False
        assert resultat.alertes == (
            Alerte(
                type=TypeAlerte.CAMION_INCONNU,
                message="Le camion INCONNU référencé dans l'affectation est inconnu.",
                camion_id="INCONNU",
            ),
        )

    def test_detecte_bloc_ne_tenant_pas_dimensionnellement(self) -> None:
        bloc = _bloc(longueur_cm=2000.0, orientation_autorisee=False)
        camion = _camion()

        resultat = verifier_affectation({"BLOC-1": "CAMION-1"}, [bloc], [camion])

        assert resultat.faisable is False
        assert resultat.alertes == (
            Alerte(
                type=TypeAlerte.BLOC_TROP_GRAND,
                message=(
                    "Le bloc BLOC-1 ne tient pas dimensionnellement dans le camion "
                    "CAMION-1 qui lui est affecté."
                ),
                bloc_id="BLOC-1",
                camion_id="CAMION-1",
            ),
        )

    def test_bloc_absent_de_l_affectation_remonte_comme_non_affecte(self) -> None:
        bloc_affecte = _bloc(id="BLOC-1")
        bloc_oublie = _bloc(id="BLOC-2")
        camion = _camion()

        resultat = verifier_affectation(
            {"BLOC-1": "CAMION-1"}, [bloc_affecte, bloc_oublie], [camion]
        )

        assert resultat.faisable is False
        assert resultat.blocs_non_affectes == ("BLOC-2",)
