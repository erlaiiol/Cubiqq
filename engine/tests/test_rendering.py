from __future__ import annotations

import xml.etree.ElementTree as ET

from engine.assignment import Alerte, TypeAlerte
from engine.models import Bloc, Camion, FixationContenu, TypeMobilite
from engine.placement import (
    AlertePlacement,
    PlanPlacement,
    PositionBloc,
    TypeAlertePlacement,
    placer_blocs,
)
from engine.rendering import (
    assigner_couleurs,
    expliquer_positions,
    formater_alertes,
    rendu_vue_arriere,
    rendu_vue_dessus,
    sequence_chargement,
)

BUDGET_TEST_S = 5.0


def _bloc(**overrides: object) -> Bloc:
    valeurs: dict[str, object] = {
        "id": "BLOC-1",
        "type_mobilite": TypeMobilite.PALETTE,
        "longueur_cm": 100.0,
        "largeur_cm": 100.0,
        "hauteur_cm": 100.0,
        "poids_kg": 100.0,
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
        "largeur_int_cm": 210.0,
        "hauteur_int_cm": 220.0,
        "largeur_porte_cm": 210.0,
        "hauteur_porte_cm": 220.0,
        "poids_max_kg": 5_000.0,
    }
    valeurs.update(overrides)
    return Camion(**valeurs)  # type: ignore[arg-type]


def _position(
    x: float, y: float, z: float, dx: float = 100.0, dy: float = 100.0, dz: float = 100.0
) -> PositionBloc:
    return PositionBloc(x_cm=x, y_cm=y, z_cm=z, longueur_cm=dx, largeur_cm=dy, hauteur_cm=dz)


class TestAssignerCouleurs:
    def test_aucun_bloc_renvoie_dictionnaire_vide(self) -> None:
        assert assigner_couleurs({}) == {}

    def test_un_seul_bloc_recoit_une_couleur(self) -> None:
        couleurs = assigner_couleurs({"B1": _position(0, 0, 0)})
        assert list(couleurs) == ["B1"]
        assert couleurs["B1"].startswith("#")
        assert len(couleurs["B1"]) == 7

    def test_blocs_adjacents_cote_a_cote_recoivent_des_couleurs_differentes(self) -> None:
        positions = {
            "A": _position(0, 0, 0),
            "B": _position(100, 0, 0),
        }
        couleurs = assigner_couleurs(positions)
        assert couleurs["A"] != couleurs["B"]

    def test_blocs_empiles_recoivent_des_couleurs_differentes(self) -> None:
        positions = {
            "BASE": _position(0, 0, 0),
            "SOMMET": _position(0, 0, 100),
        }
        couleurs = assigner_couleurs(positions)
        assert couleurs["BASE"] != couleurs["SOMMET"]

    def test_blocs_non_adjacents_peuvent_partager_une_couleur(self) -> None:
        # Deux blocs opposés en diagonale, séparés par un troisième au milieu : pas de contact
        # direct entre eux, rien n'empêche de réutiliser la même teinte.
        positions = {
            "A": _position(0, 0, 0),
            "MILIEU": _position(100, 0, 0),
            "B": _position(200, 0, 0),
        }
        couleurs = assigner_couleurs(positions)
        assert couleurs["A"] == couleurs["B"]
        assert couleurs["MILIEU"] != couleurs["A"]

    def test_contact_par_une_arete_seule_ne_compte_pas_comme_adjacent(self) -> None:
        # Deux blocs qui ne se touchent qu'en un coin (aucun chevauchement sur les 2 autres
        # axes) ne sont pas considérés adjacents : rien n'impose des couleurs différentes.
        positions = {
            "A": _position(0, 0, 0),
            "B": _position(100, 100, 0),
        }
        couleurs = assigner_couleurs(positions)
        assert couleurs["A"] == couleurs["B"]

    def test_bloc_tres_connecte_differe_de_chacun_de_ses_voisins(self) -> None:
        # NORD/SUD/EST/OUEST ne se touchent pas entre eux (seulement avec CENTRE) : rien
        # n'empêche qu'ils partagent une couleur, seul l'écart avec CENTRE est requis.
        centre = _position(100, 100, 0)
        positions = {
            "CENTRE": centre,
            "NORD": _position(100, 0, 0),
            "SUD": _position(100, 200, 0),
            "EST": _position(200, 100, 0),
            "OUEST": _position(0, 100, 0),
        }
        couleurs = assigner_couleurs(positions)
        assert all(
            couleurs[voisin] != couleurs["CENTRE"] for voisin in ("NORD", "SUD", "EST", "OUEST")
        )


class TestSequenceChargement:
    def test_sequence_vide(self) -> None:
        plan = PlanPlacement(positions={}, ordre_chargement=(), alertes=())
        assert sequence_chargement(plan) == []

    def test_sequence_numerotee_dans_l_ordre(self) -> None:
        plan = PlanPlacement(
            positions={"B1": _position(0, 0, 0), "B2": _position(100, 0, 0)},
            ordre_chargement=("B1", "B2"),
            alertes=(),
        )
        lignes = sequence_chargement(plan)
        assert len(lignes) == 2
        assert lignes[0].startswith("1. Charger B1 en position")
        assert lignes[1].startswith("2. Charger B2 en position")
        assert "x=0cm" in lignes[0]
        assert "x=100cm" in lignes[1]


class TestExpliquerPositions:
    def test_plan_vide_renvoie_dictionnaire_vide(self) -> None:
        camion = _camion()
        plan = PlanPlacement(positions={}, ordre_chargement=(), alertes=())
        assert expliquer_positions([], camion, plan) == {}

    def test_sans_sequence_retrait_mentionne_la_profondeur(self) -> None:
        camion = _camion(longueur_int_cm=400.0)
        bloc_fond = _bloc(id="FOND")
        bloc_porte = _bloc(id="PORTE")
        plan = PlanPlacement(
            positions={"FOND": _position(0, 0, 0), "PORTE": _position(300, 0, 0)},
            ordre_chargement=("FOND", "PORTE"),
            alertes=(),
        )

        explications = expliquer_positions([bloc_fond, bloc_porte], camion, plan)

        assert "fond" in explications["FOND"].lower()
        assert "porte" in explications["PORTE"].lower()

    def test_avec_sequence_retrait_mentionne_le_rang_de_retrait(self) -> None:
        camion = _camion()
        bloc_1er = _bloc(id="1ER")
        bloc_milieu = _bloc(id="MILIEU")
        bloc_dernier = _bloc(id="DERNIER")
        plan = PlanPlacement(
            positions={
                "1ER": _position(300, 0, 0),
                "MILIEU": _position(150, 0, 0),
                "DERNIER": _position(0, 0, 0),
            },
            ordre_chargement=("DERNIER", "MILIEU", "1ER"),
            alertes=(),
        )
        sequence_retrait = [frozenset({"1ER"}), frozenset({"MILIEU"}), frozenset({"DERNIER"})]

        explications = expliquer_positions(
            [bloc_1er, bloc_milieu, bloc_dernier], camion, plan, sequence_retrait
        )

        assert "premier" in explications["1ER"].lower()
        assert "dernier" in explications["DERNIER"].lower()
        assert "2ᵉ groupe" in explications["MILIEU"]

    def test_groupes_vides_ignores_dans_le_decompte(self) -> None:
        """Voir phase 11 : une étape "Départ" ou un déchargement sans blocs produit un groupe
        vide dans `sequence_retrait` — il ne doit pas fausser le décompte (ex. présenter le
        seul autre bloc comme un "2ᵉ groupe sur 3" alors qu'il n'y a que deux retraits réels).
        """
        camion = _camion()
        bloc_a = _bloc(id="A")
        bloc_b = _bloc(id="B")
        plan = PlanPlacement(
            positions={"A": _position(0, 0, 0), "B": _position(100, 0, 0)},
            ordre_chargement=("A", "B"),
            alertes=(),
        )
        # Groupes vides ("Départ", puis un déchargement sans rien à bord) entrecoupant les
        # deux seuls retraits réels.
        sequence_retrait = [
            frozenset(),
            frozenset({"A"}),
            frozenset(),
            frozenset({"B"}),
            frozenset(),
        ]

        explications = expliquer_positions([bloc_a, bloc_b], camion, plan, sequence_retrait)

        assert "premier" in explications["A"].lower()
        assert "dernier" in explications["B"].lower()

    def test_empilement_mentionne_le_support_des_deux_cotes(self) -> None:
        camion = _camion()
        base = _bloc(id="BASE", empilable=True, charge_max_supportee_kg=200.0)
        sommet = _bloc(id="SOMMET")
        plan = PlanPlacement(
            positions={
                "BASE": _position(0, 0, 0),
                "SOMMET": _position(0, 0, 100),
            },
            ordre_chargement=("BASE", "SOMMET"),
            alertes=(),
        )

        explications = expliquer_positions([base, sommet], camion, plan)

        assert "porte SOMMET" in explications["BASE"]
        assert "repose sur BASE" in explications["SOMMET"]

    def test_bloc_sans_position_est_ignore(self) -> None:
        camion = _camion()
        bloc_place = _bloc(id="PLACE")
        bloc_absent = _bloc(id="ABSENT")
        plan = PlanPlacement(
            positions={"PLACE": _position(0, 0, 0)}, ordre_chargement=("PLACE",), alertes=()
        )

        explications = expliquer_positions([bloc_place, bloc_absent], camion, plan)

        assert set(explications) == {"PLACE"}


class TestFormaterAlertes:
    def test_aucune_alerte(self) -> None:
        assert formater_alertes() == []

    def test_surcharge_prioritaire_sur_bloc_inconnu(self) -> None:
        alertes = [
            Alerte(type=TypeAlerte.BLOC_INCONNU, message="bloc inconnu", bloc_id="X"),
            Alerte(type=TypeAlerte.CAMION_SURCHARGE_POIDS, message="surcharge", camion_id="C"),
        ]
        assert formater_alertes(alertes) == ["surcharge", "bloc inconnu"]

    def test_alerte_placement_prioritaire(self) -> None:
        alertes_affectation = [
            Alerte(type=TypeAlerte.BLOC_NON_AFFECTE, message="non affecté", bloc_id="X"),
        ]
        alertes_placement = [
            AlertePlacement(
                type=TypeAlertePlacement.SOLUTION_INTROUVABLE, message="pas de solution"
            ),
        ]
        assert formater_alertes(alertes_affectation, alertes_placement) == [
            "pas de solution",
            "non affecté",
        ]


class TestRenduSvg:
    def test_vue_dessus_est_un_svg_valide_avec_les_ids(self) -> None:
        plan = PlanPlacement(
            positions={"ALPHA": _position(0, 0, 0), "BETA": _position(100, 0, 0)},
            ordre_chargement=("ALPHA", "BETA"),
            alertes=(),
        )
        svg = rendu_vue_dessus(_camion(), plan)
        racine = ET.fromstring(svg)
        assert racine.tag.endswith("svg")
        assert "ALPHA" in svg
        assert "BETA" in svg
        assert "#1" in svg
        assert "#2" in svg

    def test_vue_arriere_est_un_svg_valide_avec_les_ids(self) -> None:
        plan = PlanPlacement(
            positions={"ALPHA": _position(0, 0, 0), "BETA": _position(100, 0, 0)},
            ordre_chargement=("ALPHA", "BETA"),
            alertes=(),
        )
        svg = rendu_vue_arriere(_camion(), plan)
        racine = ET.fromstring(svg)
        assert racine.tag.endswith("svg")
        assert "ALPHA" in svg
        assert "BETA" in svg

    def test_id_avec_caracteres_speciaux_est_echappe(self) -> None:
        plan = PlanPlacement(
            positions={"<B&1>": _position(0, 0, 0)},
            ordre_chargement=("<B&1>",),
            alertes=(),
        )
        svg = rendu_vue_dessus(_camion(), plan)
        # Le XML doit rester valide (pas de "<" ou "&" bruts injectés dans le texte).
        ET.fromstring(svg)

    def test_aucun_bloc_produit_un_svg_avec_seulement_le_contour(self) -> None:
        plan = PlanPlacement(positions={}, ordre_chargement=(), alertes=())
        svg = rendu_vue_dessus(_camion(), plan)
        ET.fromstring(svg)

    def test_couleurs_fournies_explicitement_sont_reutilisees(self) -> None:
        plan = PlanPlacement(
            positions={"B1": _position(0, 0, 0)},
            ordre_chargement=("B1",),
            alertes=(),
        )
        svg = rendu_vue_dessus(_camion(), plan, couleurs={"B1": "#123456"})
        assert "#123456" in svg


class TestNonRegressionScenariosPhase3:
    def test_rendu_ne_plante_pas_sur_un_plan_avec_empilement(self) -> None:
        camion = _camion(longueur_int_cm=120.0, largeur_int_cm=100.0, hauteur_int_cm=250.0)
        base = _bloc(id="BASE", empilable=True, charge_max_supportee_kg=250.0)
        sommet = _bloc(id="SOMMET", poids_kg=150.0)

        resultat = placer_blocs(
            [base, sommet], camion, budget_temps_s=BUDGET_TEST_S, marge_cm=0.0
        )
        assert resultat.faisable is True

        svg_dessus = rendu_vue_dessus(camion, resultat)
        svg_arriere = rendu_vue_arriere(camion, resultat)
        ET.fromstring(svg_dessus)
        ET.fromstring(svg_arriere)
        assert "BASE" in svg_dessus
        assert "SOMMET" in svg_dessus

    def test_rendu_ne_plante_pas_sur_saturation(self) -> None:
        camion = _camion(longueur_int_cm=400.0, largeur_int_cm=200.0, hauteur_int_cm=100.0)
        blocs = [_bloc(id=f"B{i}", poids_kg=100.0) for i in range(8)]

        resultat = placer_blocs(
            blocs, camion, budget_temps_s=BUDGET_TEST_S, marge_cm=0.0, marge_volume_ratio=1.0
        )
        assert resultat.faisable is True

        svg_dessus = rendu_vue_dessus(camion, resultat)
        svg_arriere = rendu_vue_arriere(camion, resultat)
        ET.fromstring(svg_dessus)
        ET.fromstring(svg_arriere)
        for bloc in blocs:
            assert bloc.id in svg_dessus

    def test_rendu_sur_plan_infaisable_ne_plante_pas(self) -> None:
        camion = _camion()
        plan = PlanPlacement(
            positions={},
            ordre_chargement=(),
            alertes=(
                AlertePlacement(
                    type=TypeAlertePlacement.SOLUTION_INTROUVABLE, message="pas de solution"
                ),
            ),
        )
        svg_dessus = rendu_vue_dessus(camion, plan)
        svg_arriere = rendu_vue_arriere(camion, plan)
        ET.fromstring(svg_dessus)
        ET.fromstring(svg_arriere)
        assert sequence_chargement(plan) == []
        assert formater_alertes([], plan.alertes) == ["pas de solution"]
