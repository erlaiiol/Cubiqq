from __future__ import annotations

import pytest

from engine.models import Bloc, Camion, Essieu, FixationContenu, TypeMobilite
from engine.placement import (
    PlacementInterneError,
    PositionBloc,
    TypeAlertePlacement,
    TypeAvertissementPlacement,
    _avertissements_manutention,
    _valider_solution_ou_lever,
    placer_blocs,
)

BUDGET_TEST_S = 5.0


def _bloc(**overrides: object) -> Bloc:
    valeurs: dict[str, object] = {
        "id": "BLOC-1",
        "type_mobilite": TypeMobilite.PALETTE,
        "longueur_cm": 100.0,
        "largeur_cm": 100.0,
        "hauteur_cm": 100.0,
        "poids_kg": 200.0,
        "destination": "Lyon",
        "orientation_autorisee": False,
        "empilable": False,
        "fixation_contenu": FixationContenu.SANGLE,
    }
    valeurs.update(overrides)
    return Bloc(**valeurs)  # type: ignore[arg-type]


def _camion(**overrides: object) -> Camion:
    valeurs: dict[str, object] = {
        "id": "CAMION-1",
        "longueur_int_cm": 400.0,
        "largeur_int_cm": 200.0,
        "hauteur_int_cm": 220.0,
        "largeur_porte_cm": 200.0,
        "hauteur_porte_cm": 220.0,
        "poids_max_kg": 5_000.0,
    }
    valeurs.update(overrides)
    return Camion(**valeurs)  # type: ignore[arg-type]


def _tient_dans_camion(position: PositionBloc, camion: Camion) -> bool:
    return (
        0 <= position.x_cm
        and position.x_cm + position.longueur_cm <= camion.longueur_int_cm
        and 0 <= position.y_cm
        and position.y_cm + position.largeur_cm <= camion.largeur_int_cm
        and 0 <= position.z_cm
        and position.z_cm + position.hauteur_cm <= camion.hauteur_int_cm
    )


class TestScenariosSimples:
    def test_aucun_bloc_est_trivialement_faisable(self) -> None:
        resultat = placer_blocs([], _camion())
        assert resultat.faisable is True
        assert resultat.positions == {}
        assert resultat.ordre_chargement == ()

    def test_un_seul_bloc_est_place_dans_le_camion(self) -> None:
        bloc = _bloc()
        camion = _camion()
        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is True
        assert set(resultat.positions) == {"BLOC-1"}
        assert _tient_dans_camion(resultat.positions["BLOC-1"], camion)
        assert resultat.ordre_chargement == ("BLOC-1",)

    def test_deux_blocs_evidents_cote_a_cote(self) -> None:
        # Camion large de 200cm, deux blocs de 100x100 : tiennent côte à côte sans ambiguïté.
        # Marge de sécurité désactivée : ce test vise le non-chevauchement, pas la marge
        # (testée séparément dans TestMargeDeSecurite), et l'ajustement est ici exact (200=100+100).
        bloc_1 = _bloc(id="B1", orientation_autorisee=True)
        bloc_2 = _bloc(id="B2", orientation_autorisee=True)
        camion = _camion(longueur_int_cm=110.0, largeur_int_cm=200.0)

        resultat = placer_blocs(
            [bloc_1, bloc_2], camion, budget_temps_s=BUDGET_TEST_S, marge_cm=0.0
        )

        assert resultat.faisable is True
        p1, p2 = resultat.positions["B1"], resultat.positions["B2"]
        assert _tient_dans_camion(p1, camion)
        assert _tient_dans_camion(p2, camion)
        # Pas de chevauchement : séparés sur au moins un axe.
        assert (
            p1.x_cm + p1.longueur_cm <= p2.x_cm
            or p2.x_cm + p2.longueur_cm <= p1.x_cm
            or p1.y_cm + p1.largeur_cm <= p2.y_cm
            or p2.y_cm + p2.largeur_cm <= p1.y_cm
            or p1.z_cm + p1.hauteur_cm <= p2.z_cm
            or p2.z_cm + p2.hauteur_cm <= p1.z_cm
        )


class TestOrientationEtPorte:
    def test_bloc_non_orientable_garde_ses_dimensions_d_origine(self) -> None:
        bloc = _bloc(
            longueur_cm=150.0, largeur_cm=80.0, hauteur_cm=90.0, orientation_autorisee=False
        )
        camion = _camion(longueur_int_cm=200.0, largeur_int_cm=100.0, hauteur_int_cm=100.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is True
        position = resultat.positions["BLOC-1"]
        assert (position.longueur_cm, position.largeur_cm, position.hauteur_cm) == (
            150.0,
            80.0,
            90.0,
        )

    def test_bloc_orientable_pivote_pour_tenir(self) -> None:
        # Ne tient pas tel quel (largeur 150 > largeur intérieure 100), mais tient pivoté.
        bloc = _bloc(
            longueur_cm=80.0, largeur_cm=150.0, hauteur_cm=90.0, orientation_autorisee=True
        )
        camion = _camion(longueur_int_cm=200.0, largeur_int_cm=100.0, hauteur_int_cm=100.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is True

    def test_bloc_non_orientable_trop_large_est_infaisable(self) -> None:
        bloc = _bloc(
            longueur_cm=80.0, largeur_cm=150.0, hauteur_cm=90.0, orientation_autorisee=False
        )
        camion = _camion(longueur_int_cm=200.0, largeur_int_cm=100.0, hauteur_int_cm=100.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is False
        assert resultat.alertes[0].type is TypeAlertePlacement.SOLUTION_INTROUVABLE

    def test_porte_trop_etroite_rend_le_placement_infaisable(self) -> None:
        bloc = _bloc(orientation_autorisee=False)
        camion = _camion(largeur_porte_cm=50.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is False

    def test_porte_trop_basse_rend_le_placement_infaisable(self) -> None:
        bloc = _bloc(orientation_autorisee=False)
        camion = _camion(hauteur_porte_cm=50.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is False


class TestContraintesGlobales:
    def test_depassement_poids_total_est_infaisable_sans_appeler_le_solveur(self) -> None:
        bloc = _bloc(poids_kg=10_000.0)
        camion = _camion(poids_max_kg=5_000.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is False
        assert resultat.alertes[0].type is TypeAlertePlacement.SOLUTION_INTROUVABLE

    def test_depassement_volume_total_est_infaisable(self) -> None:
        bloc = _bloc(volume_m3=999.0)
        camion = _camion(volume_utile_m3=10.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is False


class TestEmpilement:
    def test_deux_blocs_ne_tenant_pas_au_sol_sont_empiles(self) -> None:
        # Camion dont le sol ne peut recevoir qu'une seule empreinte 100x100 : l'empilement
        # est la seule façon de faire tenir les deux blocs. Marge désactivée : l'empreinte au
        # sol est exactement celle du camion (100=100), non pertinent pour ce test d'empilement.
        camion = _camion(longueur_int_cm=120.0, largeur_int_cm=100.0, hauteur_int_cm=250.0)
        base = _bloc(id="BASE", empilable=True, charge_max_supportee_kg=250.0)
        sommet = _bloc(id="SOMMET", poids_kg=150.0)

        resultat = placer_blocs(
            [base, sommet], camion, budget_temps_s=BUDGET_TEST_S, marge_cm=0.0
        )

        assert resultat.faisable is True
        p_base = resultat.positions["BASE"]
        p_sommet = resultat.positions["SOMMET"]
        assert p_sommet.z_cm == p_base.z_cm + p_base.hauteur_cm
        assert resultat.ordre_chargement.index("BASE") < resultat.ordre_chargement.index("SOMMET")

    def test_empilement_refuse_sur_bloc_non_empilable(self) -> None:
        camion = _camion(longueur_int_cm=120.0, largeur_int_cm=100.0, hauteur_int_cm=250.0)
        base_non_empilable = _bloc(id="BASE", empilable=False)
        sommet = _bloc(id="SOMMET")

        resultat = placer_blocs([base_non_empilable, sommet], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is False

    def test_empilement_refuse_si_charge_max_supportee_depassee(self) -> None:
        camion = _camion(longueur_int_cm=120.0, largeur_int_cm=100.0, hauteur_int_cm=250.0)
        base = _bloc(id="BASE", empilable=True, charge_max_supportee_kg=50.0)
        sommet_lourd = _bloc(id="SOMMET", poids_kg=500.0)

        resultat = placer_blocs([base, sommet_lourd], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is False


class TestChargeEtSaturation:
    def test_nombreux_blocs_identiques_quasi_saturation(self) -> None:
        # 8 blocs de 1m3 (100x100x100) dans un camion de 400x200x100 (8 m3 utiles) :
        # remplissage total, doit tenir exactement sans empilement. Marges désactivées :
        # la saturation est ici volontairement exacte (8m3=8m3), pas un test de marge.
        camion = _camion(longueur_int_cm=400.0, largeur_int_cm=200.0, hauteur_int_cm=100.0)
        blocs = [_bloc(id=f"B{i}", poids_kg=100.0) for i in range(8)]

        resultat = placer_blocs(
            blocs, camion, budget_temps_s=BUDGET_TEST_S, marge_cm=0.0, marge_volume_ratio=1.0
        )

        assert resultat.faisable is True
        assert len(resultat.positions) == 8
        for position in resultat.positions.values():
            assert _tient_dans_camion(position, camion)

    def test_flotte_insuffisante_en_volume_est_infaisable(self) -> None:
        camion = _camion(longueur_int_cm=150.0, largeur_int_cm=100.0, hauteur_int_cm=100.0)
        blocs = [_bloc(id=f"B{i}", poids_kg=100.0) for i in range(3)]

        resultat = placer_blocs(blocs, camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is False


class TestMargeDeSecurite:
    def test_ajustement_exact_est_infaisable_avec_la_marge_par_defaut(self) -> None:
        bloc = _bloc(orientation_autorisee=False)
        camion = _camion(longueur_int_cm=100.0, largeur_int_cm=100.0, hauteur_int_cm=100.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is False

    def test_ajustement_exact_redevient_faisable_marge_desactivee(self) -> None:
        bloc = _bloc(orientation_autorisee=False)
        camion = _camion(longueur_int_cm=100.0, largeur_int_cm=100.0, hauteur_int_cm=100.0)

        resultat = placer_blocs(
            [bloc], camion, budget_temps_s=BUDGET_TEST_S, marge_cm=0.0, marge_volume_ratio=1.0
        )

        assert resultat.faisable is True

    def test_position_respecte_bien_la_marge_de_securite(self) -> None:
        bloc = _bloc(orientation_autorisee=False)
        camion = _camion(longueur_int_cm=105.0, largeur_int_cm=105.0, hauteur_int_cm=105.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S, marge_cm=3.0)

        assert resultat.faisable is True
        position = resultat.positions["BLOC-1"]
        assert position.x_cm + position.longueur_cm <= 102.0
        assert position.y_cm + position.largeur_cm <= 102.0
        assert position.z_cm + position.hauteur_cm <= 102.0


class TestOrdreDechargement:
    def test_ordre_destinations_pousse_les_arrets_tardifs_plus_pres_du_fond(self) -> None:
        camion = _camion(longueur_int_cm=250.0, largeur_int_cm=200.0, hauteur_int_cm=110.0)
        bloc_tot = _bloc(id="TOT", destination="Lyon")
        bloc_tard = _bloc(id="TARD", destination="Marseille")

        resultat = placer_blocs(
            [bloc_tot, bloc_tard],
            camion,
            budget_temps_s=BUDGET_TEST_S,
            ordre_destinations=["Lyon", "Marseille"],
        )

        assert resultat.faisable is True
        # Marseille (dernier arrêt) doit être chargé en premier, donc au fond (x plus petit,
        # x=0 = fond) — pour être déchargé en dernier, après Lyon (premier arrêt, côté porte).
        assert resultat.positions["TARD"].x_cm <= resultat.positions["TOT"].x_cm
        assert resultat.ordre_chargement.index("TARD") < resultat.ordre_chargement.index("TOT")

    def test_bloc_avec_destination_absente_de_l_ordre_est_ignore_dans_le_score(self) -> None:
        camion = _camion()
        bloc_connu = _bloc(id="CONNU", destination="Lyon")
        bloc_inconnu = _bloc(id="INCONNU", destination="Bordeaux")

        resultat = placer_blocs(
            [bloc_connu, bloc_inconnu],
            camion,
            budget_temps_s=BUDGET_TEST_S,
            ordre_destinations=["Lyon", "Marseille"],
        )

        assert resultat.faisable is True

    def test_ordre_destinations_avec_plus_de_deux_arrets_est_respecte(self) -> None:
        """Généralisation multi-arrêts (voir phase 9) : le terme d'objectif ne suppose pas un
        dépôt unique, il s'applique à un nombre arbitraire de destinations distinctes.
        """
        camion = _camion(longueur_int_cm=310.0, largeur_int_cm=200.0, hauteur_int_cm=110.0)
        bloc_1er = _bloc(id="1ER", destination="Lyon")
        bloc_2e = _bloc(id="2E", destination="Marseille")
        bloc_3e = _bloc(id="3E", destination="Bordeaux")

        resultat = placer_blocs(
            [bloc_1er, bloc_2e, bloc_3e],
            camion,
            budget_temps_s=BUDGET_TEST_S,
            ordre_destinations=["Lyon", "Marseille", "Bordeaux"],
        )

        assert resultat.faisable is True
        # Dernier arrêt (Bordeaux) chargé en premier (le plus profond), premier arrêt (Lyon)
        # chargé en dernier (le plus proche de la porte).
        assert (
            resultat.positions["3E"].x_cm
            <= resultat.positions["2E"].x_cm
            <= resultat.positions["1ER"].x_cm
        )
        assert (
            resultat.ordre_chargement.index("3E")
            < resultat.ordre_chargement.index("2E")
            < resultat.ordre_chargement.index("1ER")
        )


class TestSequenceRetrait:
    """Voir phase 11 : `sequence_retrait` (bloc par bloc, mission) joue le même rôle que
    `ordre_destinations` (texte, ad hoc) pour l'ordre de profondeur, avec des identifiants de
    bloc exacts plutôt qu'un appariement texte.
    """

    def test_sequence_retrait_pousse_les_blocs_retires_tard_plus_pres_du_fond(self) -> None:
        camion = _camion(longueur_int_cm=250.0, largeur_int_cm=200.0, hauteur_int_cm=110.0)
        bloc_tot = _bloc(id="TOT")
        bloc_tard = _bloc(id="TARD")

        resultat = placer_blocs(
            [bloc_tot, bloc_tard],
            camion,
            budget_temps_s=BUDGET_TEST_S,
            sequence_retrait=[frozenset({"TOT"}), frozenset({"TARD"})],
        )

        assert resultat.faisable is True
        # TARD (retiré en second) doit être chargé en premier, donc au fond (x plus petit) —
        # pour être retiré en dernier, après TOT (retiré en premier, côté porte).
        assert resultat.positions["TARD"].x_cm <= resultat.positions["TOT"].x_cm
        assert resultat.ordre_chargement.index("TARD") < resultat.ordre_chargement.index("TOT")

    def test_bloc_absent_de_la_sequence_est_ignore_dans_le_score(self) -> None:
        camion = _camion()
        bloc_connu = _bloc(id="CONNU")
        bloc_inconnu = _bloc(id="INCONNU")

        resultat = placer_blocs(
            [bloc_connu, bloc_inconnu],
            camion,
            budget_temps_s=BUDGET_TEST_S,
            sequence_retrait=[frozenset({"CONNU"})],
        )

        assert resultat.faisable is True

    def test_sequence_retrait_sans_bloc_correspondant_ne_leve_pas(self) -> None:
        camion = _camion()
        bloc_1 = _bloc(id="B1")
        bloc_2 = _bloc(id="B2")

        resultat = placer_blocs(
            [bloc_1, bloc_2],
            camion,
            budget_temps_s=BUDGET_TEST_S,
            sequence_retrait=[frozenset({"INCONNU"})],
        )

        assert resultat.faisable is True


class TestAvertissementsManutention:
    """Voir phase 11 : détection non bloquante des cas où retirer un bloc plus tôt obligerait
    à en déplacer un autre resté plus longtemps à bord — appelée directement sur des positions
    synthétiques, comme `TestRevalidationPostSolveur`, indépendamment du solveur.
    """

    def test_inversion_laterale_detectee(self) -> None:
        bloc_tot = _bloc(id="TOT")
        bloc_tard = _bloc(id="TARD")
        positions = {
            "TOT": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "TARD": PositionBloc(100.0, 0.0, 0.0, 100.0, 100.0, 100.0),
        }

        avertissements = _avertissements_manutention(
            [bloc_tot, bloc_tard], positions, [frozenset({"TOT"}), frozenset({"TARD"})]
        )

        assert len(avertissements) == 1
        assert (
            avertissements[0].type
            == TypeAvertissementPlacement.MANUTENTION_INTERMEDIAIRE_REQUISE
        )
        assert "TOT" in avertissements[0].message
        assert "TARD" in avertissements[0].message

    def test_inversion_verticale_detectee(self) -> None:
        bloc_tot = _bloc(id="TOT", empilable=True, charge_max_supportee_kg=500.0)
        bloc_tard = _bloc(id="TARD")
        positions = {
            "TOT": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "TARD": PositionBloc(0.0, 0.0, 100.0, 100.0, 100.0, 100.0),
        }

        avertissements = _avertissements_manutention(
            [bloc_tot, bloc_tard], positions, [frozenset({"TOT"}), frozenset({"TARD"})]
        )

        assert len(avertissements) == 1

    def test_aucune_inversion_si_deja_accessible(self) -> None:
        bloc_tot = _bloc(id="TOT")
        bloc_tard = _bloc(id="TARD")
        positions = {
            "TOT": PositionBloc(100.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "TARD": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0),
        }

        assert (
            _avertissements_manutention(
                [bloc_tot, bloc_tard], positions, [frozenset({"TOT"}), frozenset({"TARD"})]
            )
            == ()
        )

    def test_blocs_de_meme_rang_ignores(self) -> None:
        bloc_a = _bloc(id="A")
        bloc_b = _bloc(id="B")
        positions = {
            "A": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "B": PositionBloc(100.0, 0.0, 0.0, 100.0, 100.0, 100.0),
        }

        assert (
            _avertissements_manutention([bloc_a, bloc_b], positions, [frozenset({"A", "B"})])
            == ()
        )

    def test_ordre_des_blocs_dans_la_liste_ne_change_pas_la_detection(self) -> None:
        bloc_tot = _bloc(id="TOT")
        bloc_tard = _bloc(id="TARD")
        positions = {
            "TOT": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "TARD": PositionBloc(100.0, 0.0, 0.0, 100.0, 100.0, 100.0),
        }

        # bloc_tard passé avant bloc_tot dans la liste, alors que son rang est supérieur —
        # la détection ne doit pas dépendre de l'ordre d'itération.
        avertissements = _avertissements_manutention(
            [bloc_tard, bloc_tot], positions, [frozenset({"TOT"}), frozenset({"TARD"})]
        )

        assert len(avertissements) == 1

    def test_un_seul_avertissement_par_bloc_bloque(self) -> None:
        bloc_tot = _bloc(id="TOT")
        bloc_tard_1 = _bloc(id="TARD1")
        bloc_tard_2 = _bloc(id="TARD2")
        positions = {
            "TOT": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "TARD1": PositionBloc(100.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "TARD2": PositionBloc(100.0, 0.0, 0.0, 100.0, 100.0, 100.0),
        }

        avertissements = _avertissements_manutention(
            [bloc_tot, bloc_tard_1, bloc_tard_2],
            positions,
            [frozenset({"TOT"}), frozenset({"TARD1"}), frozenset({"TARD2"})],
        )

        assert len(avertissements) == 1

    def test_bloc_hors_sequence_retrait_ignore(self) -> None:
        bloc_note = _bloc(id="NOTE")
        bloc_hors = _bloc(id="HORS")
        positions = {
            "NOTE": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "HORS": PositionBloc(100.0, 0.0, 0.0, 100.0, 100.0, 100.0),
        }

        assert (
            _avertissements_manutention([bloc_note, bloc_hors], positions, [frozenset({"NOTE"})])
            == ()
        )


class TestPrioriteObjectif:
    """La compacité doit rester l'objectif dominant (voir le commentaire de priorité en tête
    de fichier) quel que soit le poids des blocs en jeu — un centre de gravité ou un excès
    d'essieu exprimés en kg·cm ne doivent jamais, une fois normalisés, éclipser la compacité
    (en cm) simplement parce que les poids en jeu sont élevés. Régression constatée lors de la
    vérification manuelle de la phase 9 avant normalisation des termes.
    """

    def test_la_compacite_domine_le_centre_de_gravite_meme_avec_un_bloc_tres_lourd(self) -> None:
        camion = _camion(longueur_int_cm=1000.0, largeur_int_cm=250.0, hauteur_int_cm=250.0)
        bloc = _bloc(poids_kg=900.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is True
        # Sans normalisation, le terme de centre de gravité (en kg·cm) pousserait ce bloc très
        # lourd vers le centre du camion (~x=450) pour minimiser l'écart pondéré, au mépris de
        # la compacité — ce test échouait avant la correction (bloc trouvé vers x=449).
        assert resultat.positions["BLOC-1"].x_cm == 0.0

    def test_la_compacite_domine_l_essieu_meme_avec_un_bloc_tres_lourd(self) -> None:
        camion = _camion(
            longueur_int_cm=1000.0,
            largeur_int_cm=250.0,
            hauteur_int_cm=250.0,
            essieux=(
                Essieu(position_cm=0.0, charge_max_kg=500.0),
                Essieu(position_cm=1000.0, charge_max_kg=500.0),
            ),
        )
        bloc = _bloc(poids_kg=900.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is True
        # L'excès est le même (400kg) quelle que soit la zone occupée par cet unique bloc —
        # la compacité doit donc rester seule décisionnaire et le pousser au fond (x=0).
        assert resultat.positions["BLOC-1"].x_cm == 0.0
        assert len(resultat.avertissements) == 1


class TestPonderationEssieux:
    """Voir phase 9 : les essieux ne sont jamais une contrainte bloquante, seulement une
    préférence d'optimisation et un avertissement informatif sur le plan retenu.
    """

    def test_le_solveur_prefere_l_arrangement_qui_respecte_les_essieux(self) -> None:
        """Deux arrangements également compacts, et le centre de gravité est symétrique donc
        indifférent entre les deux (heavy/light échangés par réflexion) — seul le terme
        d'objectif essieux les distingue.
        """
        camion = _camion(
            longueur_int_cm=300.0,
            largeur_int_cm=100.0,
            hauteur_int_cm=100.0,
            essieux=(
                Essieu(position_cm=0.0, charge_max_kg=500.0),
                Essieu(position_cm=300.0, charge_max_kg=2000.0),
            ),
        )
        lourd = _bloc(
            id="LOURD", longueur_cm=150.0, largeur_cm=100.0, hauteur_cm=100.0, poids_kg=900.0
        )
        leger = _bloc(
            id="LEGER", longueur_cm=150.0, largeur_cm=100.0, hauteur_cm=100.0, poids_kg=50.0
        )

        resultat = placer_blocs(
            [lourd, leger],
            camion,
            budget_temps_s=BUDGET_TEST_S,
            marge_cm=0.0,
            marge_volume_ratio=1.0,
        )

        assert resultat.faisable is True
        # Essieu de 300cm (charge max 2000kg) peut porter le bloc lourd sans dépassement,
        # contrairement à celui de 0cm (charge max 500kg) — le bloc lourd doit donc se
        # retrouver dans la zone arrière (x >= 150).
        assert resultat.positions["LOURD"].x_cm == 150.0
        assert resultat.positions["LEGER"].x_cm == 0.0
        assert resultat.avertissements == ()

    def test_depassement_inevitable_produit_un_avertissement_non_bloquant(self) -> None:
        camion = _camion(
            poids_max_kg=6_000.0,
            essieux=(
                Essieu(position_cm=0.0, charge_max_kg=1_000.0),
                Essieu(position_cm=400.0, charge_max_kg=1_000.0),
            ),
        )
        bloc = _bloc(poids_kg=5_000.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        # Un plan est produit malgré le dépassement inévitable (poids > charge max de chaque
        # essieu pris individuellement) — jamais de blocage pour une simple estimation.
        assert resultat.faisable is True
        assert len(resultat.avertissements) == 1
        assert resultat.avertissements[0].type == TypeAvertissementPlacement.ESSIEU_CHARGE_ELEVEE
        assert "essieu" in resultat.avertissements[0].message.lower()

    def test_un_seul_essieu_declare_est_traite_comme_la_charge_totale(self) -> None:
        """Cas dégénéré à un seul essieu (voir `_ponderer_essieux`) : toute la charge des
        blocs lui est attribuée, quelle que soit leur position — équivalent à une seconde
        vérification (indicative) du poids total.
        """
        camion = _camion(
            poids_max_kg=6_000.0,
            essieux=(Essieu(position_cm=150.0, charge_max_kg=1_000.0),),
        )
        bloc = _bloc(poids_kg=5_000.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is True
        assert len(resultat.avertissements) == 1
        assert resultat.avertissements[0].type == TypeAvertissementPlacement.ESSIEU_CHARGE_ELEVEE

    def test_camion_sans_essieux_ne_produit_jamais_d_avertissement(self) -> None:
        camion = _camion()
        bloc = _bloc(poids_kg=4_999.0)

        resultat = placer_blocs([bloc], camion, budget_temps_s=BUDGET_TEST_S)

        assert resultat.faisable is True
        assert resultat.avertissements == ()


class TestRevalidationPostSolveur:
    """Teste directement `_valider_solution_ou_lever` : la revalidation post-solveur doit
    détecter toute violation de contrainte dure sur des positions synthétiques, indépendamment
    du solveur (voir development-rules.md, "ne jamais faire confiance aveuglément" au solveur).
    """

    def test_position_hors_du_volume_du_camion_leve(self) -> None:
        bloc = _bloc()
        camion = _camion()
        positions = {"BLOC-1": PositionBloc(500.0, 0.0, 0.0, 100.0, 100.0, 100.0)}

        with pytest.raises(PlacementInterneError, match="sort du volume utile"):
            _valider_solution_ou_lever([bloc], camion, positions, marge_cm=0.0)

    def test_position_ne_passant_pas_par_la_porte_leve(self) -> None:
        bloc = _bloc(longueur_cm=100.0, largeur_cm=100.0, hauteur_cm=100.0)
        camion = _camion(largeur_porte_cm=50.0)
        positions = {"BLOC-1": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0)}

        with pytest.raises(PlacementInterneError, match="ne passerait pas par la porte"):
            _valider_solution_ou_lever([bloc], camion, positions, marge_cm=0.0)

    def test_orientation_ne_correspondant_a_aucune_permutation_leve(self) -> None:
        bloc = _bloc(
            longueur_cm=100.0, largeur_cm=80.0, hauteur_cm=60.0, orientation_autorisee=False
        )
        camion = _camion()
        positions = {"BLOC-1": PositionBloc(0.0, 0.0, 0.0, 60.0, 80.0, 100.0)}

        with pytest.raises(PlacementInterneError, match="orientation invalide"):
            _valider_solution_ou_lever([bloc], camion, positions, marge_cm=0.0)

    def test_chevauchement_leve(self) -> None:
        bloc_1 = _bloc(id="B1")
        bloc_2 = _bloc(id="B2")
        camion = _camion()
        positions = {
            "B1": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "B2": PositionBloc(50.0, 50.0, 0.0, 100.0, 100.0, 100.0),
        }

        with pytest.raises(PlacementInterneError, match="se chevauchent"):
            _valider_solution_ou_lever([bloc_1, bloc_2], camion, positions, marge_cm=0.0)

    def test_bloc_flottant_sans_support_leve(self) -> None:
        bloc = _bloc()
        camion = _camion()
        positions = {"BLOC-1": PositionBloc(0.0, 0.0, 50.0, 100.0, 100.0, 100.0)}

        with pytest.raises(PlacementInterneError, match="ni au sol ni supporté"):
            _valider_solution_ou_lever([bloc], camion, positions, marge_cm=0.0)

    def test_bloc_repose_sur_un_support_non_empilable_leve(self) -> None:
        base_non_empilable = _bloc(id="BASE", empilable=False)
        sommet = _bloc(id="SOMMET")
        camion = _camion()
        positions = {
            "BASE": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "SOMMET": PositionBloc(0.0, 0.0, 100.0, 100.0, 100.0, 100.0),
        }

        with pytest.raises(PlacementInterneError, match="n'est pas empilable"):
            _valider_solution_ou_lever(
                [base_non_empilable, sommet], camion, positions, marge_cm=0.0
            )

    def test_charge_supportee_depassee_leve(self) -> None:
        base = _bloc(id="BASE", empilable=True, charge_max_supportee_kg=10.0)
        sommet = _bloc(id="SOMMET", poids_kg=500.0)
        camion = _camion()
        positions = {
            "BASE": PositionBloc(0.0, 0.0, 0.0, 100.0, 100.0, 100.0),
            "SOMMET": PositionBloc(0.0, 0.0, 100.0, 100.0, 100.0, 100.0),
        }

        with pytest.raises(PlacementInterneError, match="supporte .* kg pour"):
            _valider_solution_ou_lever([base, sommet], camion, positions, marge_cm=0.0)
