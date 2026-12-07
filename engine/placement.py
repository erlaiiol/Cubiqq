"""Moteur de placement géométrique 3D : position et orientation de chaque `Bloc` dans un `Camion`.

Résout le problème via OR-Tools/CP-SAT (voir [architecture.md](../docs/architecture.md)) :
c'est le cœur du 3D Bin Packing Problem décrit dans [docs/optimization.md](../docs/optimization.md).
Prend en entrée les blocs déjà affectés à un camion (sortie de la
[phase 2](../docs/phase/phase-2-moteur-affectation.md)) et produit soit un plan de placement
complet (tous les blocs placés), soit une alerte d'infaisabilité — jamais un plan partiel
présenté comme valide.

Unités : dimensions/positions en cm, poids en kg, volume en m3 (voir `engine/models.py`).
Le solveur CP-SAT exige des domaines entiers : en interne, dimensions et positions sont
arrondies au centimètre entier le plus proche (résolution largement suffisante pour du
chargement de camion), et les poids au kilogramme entier le plus proche pour la seule
contrainte de charge supportée en empilement (les vérifications globales de poids/volume,
elles, restent en float exact — voir `_poids_et_volume_totaux_ok`).
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from enum import Enum

from ortools.sat.python import cp_model

from engine.models import Bloc, Camion
from engine.validation import (
    MARGE_SECURITE_CM_DEFAUT,
    MARGE_SECURITE_VOLUME_RATIO_DEFAUT,
    dimensions_utiles,
    orientations_possibles,
    porte_utile,
    volume_utile_avec_marge,
)

# Budget de résolution par défaut : privilégier une solution correcte rapide à l'optimum
# global (voir docs/optimization.md), compatible avec un usage opérationnel (quelques secondes).
BUDGET_TEMPS_DEFAUT_S = 10.0

# Poids de la fonction objectif (contraintes souples, voir docs/optimization.md), documentés
# explicitement comme l'exige development-rules.md. Priorité décroissante :
# 1. Compacité (proxy du remplissage / minimisation des espaces perdus) : c'est l'objectif
#    business principal cité en premier dans les contraintes souples. Concrètement, minimiser
#    max(x + longueur) pousse tous les blocs contre x=0 (le fond du camion, voir
#    `PositionBloc`) : on charge toujours en remplissant le fond en premier, l'espace vide
#    éventuel reste groupé côté porte plutôt que dispersé.
# 2. Centre de gravité longitudinal : barycentre pondéré du chargement le long de l'axe
#    longueur, rapproché du centre géométrique du camion — impact sécurité (stabilité
#    routière), donc pondéré plus fort que l'axe transversal.
# 3. Centre de gravité transversal : même nature, sur l'axe largeur, impact généralement
#    moindre en pratique.
# 4. Anti-manutention / ordre de déchargement précis (voir phase 11) : quand l'appelant
#    fournit `sequence_retrait` (dérivé des vraies tâches de dépôt d'une mission, bloc par
#    bloc — voir `api/mission_taches.py::sequence_retrait_de_la_mission`), pousse les blocs
#    retirés tôt vers la porte et ceux retirés tard vers le fond, pour limiter les cas où un
#    bloc doit être déplacé en cours de route pour en libérer un autre. Pondéré plus fort que
#    l'équilibrage essieux/l'ordre texte ci-dessous car la donnée est exacte (bloc par bloc),
#    pas une approximation.
# 5. Équilibrage indicatif des essieux (voir phase 9) : préférence de répartition par essieu
#    quand `Camion.essieux` est renseigné, nulle sinon. Volontairement plus faible — c'est une
#    estimation approximative (modèle par zones, voir `_ModeleCpSat._ponderer_essieux`),
#    jamais une contrainte, donc jamais autorisée à dégrader significativement les autres
#    objectifs pour la satisfaire.
# 6. Ordre de déchargement texte (mode ad hoc uniquement, voir `placer_blocs`) : même principe
#    que 4, mais via un appariement texte `Bloc.destination` moins fiable qu'un lien de tâche
#    exact — pondéré plus faible en conséquence, et mutuellement exclusif avec `sequence_retrait`.
POIDS_OBJECTIF_COMPACITE = 10
POIDS_OBJECTIF_CENTRE_GRAVITE_LONGITUDINAL = 3
POIDS_OBJECTIF_CENTRE_GRAVITE_TRANSVERSAL = 2
POIDS_OBJECTIF_ANTI_MANUTENTION = 2
POIDS_OBJECTIF_EQUILIBRE_ESSIEUX = 2
POIDS_OBJECTIF_ORDRE_DECHARGEMENT = 1


class PlacementInterneError(RuntimeError):
    """Levée quand une solution retournée par le solveur viole une contrainte dure.

    Ne devrait jamais se produire si le modèle CP-SAT est correct : signale un bug du moteur,
    pas un cas métier infaisable (voir la revalidation post-solveur systématique exigée par
    development-rules.md).
    """


class TypeAlertePlacement(Enum):
    """Catégorie structurée d'une alerte de placement."""

    SOLUTION_INTROUVABLE = "solution_introuvable"


@dataclass(frozen=True)
class AlertePlacement:
    """Une alerte structurée signalant qu'aucun plan de placement valide n'a été trouvé."""

    type: TypeAlertePlacement
    message: str


class TypeAvertissementPlacement(Enum):
    """Catégorie structurée d'un avertissement de placement — informatif uniquement, jamais
    un motif de rejet d'un plan par ailleurs valide (voir
    [phase 9](../docs/phase/phase-9-optimisations-avancees.md)).
    """

    ESSIEU_CHARGE_ELEVEE = "essieu_charge_elevee"
    MANUTENTION_INTERMEDIAIRE_REQUISE = "manutention_intermediaire_requise"


@dataclass(frozen=True)
class AvertissementPlacement:
    """Une information non bloquante sur un plan par ailleurs valide et retenu tel quel.

    Distinct d'`AlertePlacement` par construction : `PlanPlacement.faisable` ne dépend que
    des alertes, jamais des avertissements — la réalité terrain reste toujours plus souple
    qu'une estimation théorique simplifiée, et l'app ne doit jamais imposer une rigidité qui
    priverait la personne sur le terrain de son autonomie de jugement.
    """

    type: TypeAvertissementPlacement
    message: str


@dataclass(frozen=True)
class PositionBloc:
    """Position et orientation retenues pour un bloc dans le camion.

    `x_cm`/`y_cm`/`z_cm` : coin du bloc le plus proche de l'origine, sur les axes
    longueur/largeur/hauteur du camion. `x_cm = 0` correspond au fond du camion (paroi
    opposée à la porte) ; `x_cm` croissant se rapproche de la porte. On charge toujours en
    poussant au maximum vers le fond (voir `POIDS_OBJECTIF_COMPACITE`) : l'espace vide, s'il y
    en a, se trouve côté porte, jamais dispersé au milieu du chargement.
    `longueur_cm`/`largeur_cm`/`hauteur_cm` : dimensions effectives du bloc une fois
    l'orientation choisie appliquée (une permutation de ses dimensions d'origine).
    """

    x_cm: float
    y_cm: float
    z_cm: float
    longueur_cm: float
    largeur_cm: float
    hauteur_cm: float


@dataclass
class PlanPlacement:
    """Résultat d'un calcul de placement géométrique pour un camion."""

    positions: dict[str, PositionBloc]
    ordre_chargement: tuple[str, ...]
    alertes: tuple[AlertePlacement, ...]
    avertissements: tuple[AvertissementPlacement, ...] = ()

    @property
    def faisable(self) -> bool:
        """Vrai si un plan de placement complet a été trouvé, sans alerte.

        Insensible à `avertissements` par construction : un plan avec avertissement(s) reste
        pleinement faisable (voir `AvertissementPlacement`).
        """
        return not self.alertes


_RESOLUTION_CM = 1
_RESOLUTION_KG = 1


def _arrondi_cm(valeur: float) -> int:
    return round(valeur / _RESOLUTION_CM)


def _arrondi_kg(valeur: float) -> int:
    return round(valeur / _RESOLUTION_KG)


def _poids_et_volume_totaux_ok(
    blocs: list[Bloc], camion: Camion, marge_volume_ratio: float
) -> bool:
    """Garde-fou rapide avant résolution : les contraintes globales de la phase 2 sont-elles
    respectées ? Ces sommes ne dépendent pas du placement géométrique, inutile de solliciter
    le solveur si elles sont déjà violées (voir
    [phase-2](../docs/phase/phase-2-moteur-affectation.md)).
    """
    poids_total = sum(bloc.poids_kg for bloc in blocs)
    volume_total = sum(bloc.volume_m3 or 0.0 for bloc in blocs)
    return poids_total <= camion.poids_max_kg and volume_total <= volume_utile_avec_marge(
        camion, marge_volume_ratio
    )


def placer_blocs(
    blocs: list[Bloc],
    camion: Camion,
    budget_temps_s: float = BUDGET_TEMPS_DEFAUT_S,
    ordre_destinations: list[str] | None = None,
    sequence_retrait: list[frozenset[str]] | None = None,
    marge_cm: float = MARGE_SECURITE_CM_DEFAUT,
    marge_volume_ratio: float = MARGE_SECURITE_VOLUME_RATIO_DEFAUT,
) -> PlanPlacement:
    """Calcule le placement 3D (position + orientation) de chaque bloc dans le camion.

    `ordre_destinations`, si fourni, liste les destinations dans l'ordre de la tournée
    (premier arrêt en premier), appariées au champ texte `Bloc.destination` — mode ad hoc
    uniquement (voir docs/optimization.md). `sequence_retrait`, si fourni, liste dans l'ordre
    les ensembles de blocs qui quittent le chargement à chaque étape d'une mission (voir
    [phase 11](../docs/phase/phase-11-rejeu-trajet.md),
    `api/mission_taches.py::sequence_retrait_de_la_mission`) — bloc par bloc, pas de texte,
    donc pondéré plus fort et prioritaire sur `ordre_destinations` si les deux sont fournis
    (ne devrait normalement pas arriver : un calcul dérivé d'une mission n'utilise plus
    `ordre_destinations`). Dans les deux cas, les blocs des étapes les plus tardives sont
    poussés plus profondément dans le camion (loin de la porte), pour respecter la règle
    "dernier chargé = premier déchargé" et limiter les manutentions intermédiaires. Sans aucun
    des deux arguments, ces termes de l'objectif sont simplement nuls.

    `marge_cm`/`marge_volume_ratio` : marge de sécurité sur les tailles (voir
    `engine.validation`) — le camion utilisé pour le solveur est légèrement plus petit que
    ses dimensions déclarées, pour absorber l'écart entre dimensions théoriques et réalité
    terrain.

    Retourne un plan complet (tous les blocs placés) ou un plan avec alerte(s) — jamais de
    placement partiel présenté comme valide (voir development-rules.md, "fail loud").
    """
    if not blocs:
        return PlanPlacement(positions={}, ordre_chargement=(), alertes=())

    if not _poids_et_volume_totaux_ok(blocs, camion, marge_volume_ratio):
        return PlanPlacement(
            positions={},
            ordre_chargement=(),
            alertes=(
                AlertePlacement(
                    type=TypeAlertePlacement.SOLUTION_INTROUVABLE,
                    message=(
                        "Le poids ou le volume total des blocs dépasse la capacité du camion "
                        f"{camion.id} — aucun placement géométrique n'est possible."
                    ),
                ),
            ),
        )

    modele = _ModeleCpSat(blocs, camion, ordre_destinations, sequence_retrait, marge_cm)

    solveur = cp_model.CpSolver()
    solveur.parameters.max_time_in_seconds = budget_temps_s
    statut = solveur.Solve(modele.model)

    if statut not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        nom_statut = solveur.StatusName(statut)
        return PlanPlacement(
            positions={},
            ordre_chargement=(),
            alertes=(
                AlertePlacement(
                    type=TypeAlertePlacement.SOLUTION_INTROUVABLE,
                    message=(
                        f"Aucun plan de placement trouvé pour le camion {camion.id} dans le "
                        f"budget de {budget_temps_s}s imparti (statut solveur : {nom_statut})."
                    ),
                ),
            ),
        )

    positions = modele.extraire_positions(solveur)
    _valider_solution_ou_lever(blocs, camion, positions, marge_cm)
    ordre_chargement = _ordre_chargement(positions)
    avertissements = _avertissements_essieux(blocs, camion, positions) + (
        _avertissements_manutention(blocs, positions, sequence_retrait)
        if sequence_retrait is not None
        else ()
    )

    return PlanPlacement(
        positions=positions,
        ordre_chargement=ordre_chargement,
        alertes=(),
        avertissements=avertissements,
    )


class _ModeleCpSat:
    """Construction du modèle CP-SAT : une instance par appel à `placer_blocs`."""

    def __init__(
        self,
        blocs: list[Bloc],
        camion: Camion,
        ordre_destinations: list[str] | None,
        sequence_retrait: list[frozenset[str]] | None,
        marge_cm: float,
    ) -> None:
        self.blocs = blocs
        self.model = cp_model.CpModel()

        longueur_utile, largeur_utile, hauteur_utile = dimensions_utiles(camion, marge_cm)
        largeur_porte_utile, hauteur_porte_utile = porte_utile(camion, marge_cm)
        longueur_camion = _arrondi_cm(longueur_utile)
        largeur_camion = _arrondi_cm(largeur_utile)
        hauteur_camion = _arrondi_cm(hauteur_utile)
        largeur_porte = _arrondi_cm(largeur_porte_utile)
        hauteur_porte = _arrondi_cm(hauteur_porte_utile)

        self.x: dict[int, cp_model.IntVar] = {}
        self.y: dict[int, cp_model.IntVar] = {}
        self.z: dict[int, cp_model.IntVar] = {}
        self.dx: dict[int, cp_model.IntVar] = {}
        self.dy: dict[int, cp_model.IntVar] = {}
        self.dz: dict[int, cp_model.IntVar] = {}

        for i, bloc in enumerate(blocs):
            self.x[i] = self.model.new_int_var(0, longueur_camion, f"x_{i}")
            self.y[i] = self.model.new_int_var(0, largeur_camion, f"y_{i}")
            self.z[i] = self.model.new_int_var(0, hauteur_camion, f"z_{i}")
            self.dx[i] = self.model.new_int_var(1, longueur_camion, f"dx_{i}")
            self.dy[i] = self.model.new_int_var(1, largeur_camion, f"dy_{i}")
            self.dz[i] = self.model.new_int_var(1, hauteur_camion, f"dz_{i}")

            self.model.add(self.x[i] + self.dx[i] <= longueur_camion)
            self.model.add(self.y[i] + self.dy[i] <= largeur_camion)
            self.model.add(self.z[i] + self.dz[i] <= hauteur_camion)

            self._contraindre_orientation(i, bloc)

            # Un bloc doit pouvoir passer par la porte quelle que soit sa position finale
            # dans le camion (chargement par l'arrière, le long de l'axe longueur).
            self.model.add(self.dy[i] <= largeur_porte)
            self.model.add(self.dz[i] <= hauteur_porte)

        self._contraindre_non_chevauchement()
        repose_sur = self._contraindre_empilement()
        self._definir_objectif(
            camion,
            ordre_destinations,
            sequence_retrait,
            longueur_camion,
            largeur_camion,
            repose_sur,
        )

    def _contraindre_orientation(self, i: int, bloc: Bloc) -> None:
        orientations = list(dict.fromkeys(orientations_possibles(bloc)))
        orientations_cm = [tuple(_arrondi_cm(d) for d in o) for o in orientations]

        choix = [
            self.model.new_bool_var(f"orientation_{i}_{k}") for k in range(len(orientations_cm))
        ]
        self.model.add_exactly_one(choix)

        paires = list(zip(choix, orientations_cm, strict=True))
        self.model.add(self.dx[i] == sum(c * o[0] for c, o in paires))
        self.model.add(self.dy[i] == sum(c * o[1] for c, o in paires))
        self.model.add(self.dz[i] == sum(c * o[2] for c, o in paires))

    def _contraindre_non_chevauchement(self) -> None:
        n = len(self.blocs)
        for i in range(n):
            for j in range(i + 1, n):
                gauche = self.model.new_bool_var(f"gauche_{i}_{j}")
                droite = self.model.new_bool_var(f"droite_{i}_{j}")
                devant = self.model.new_bool_var(f"devant_{i}_{j}")
                derriere = self.model.new_bool_var(f"derriere_{i}_{j}")
                dessous = self.model.new_bool_var(f"dessous_{i}_{j}")
                dessus = self.model.new_bool_var(f"dessus_{i}_{j}")

                self.model.add(self.x[i] + self.dx[i] <= self.x[j]).OnlyEnforceIf(gauche)
                self.model.add(self.x[j] + self.dx[j] <= self.x[i]).OnlyEnforceIf(droite)
                self.model.add(self.y[i] + self.dy[i] <= self.y[j]).OnlyEnforceIf(devant)
                self.model.add(self.y[j] + self.dy[j] <= self.y[i]).OnlyEnforceIf(derriere)
                self.model.add(self.z[i] + self.dz[i] <= self.z[j]).OnlyEnforceIf(dessous)
                self.model.add(self.z[j] + self.dz[j] <= self.z[i]).OnlyEnforceIf(dessus)

                self.model.add_bool_or([gauche, droite, devant, derriere, dessous, dessus])

    def _contraindre_empilement(self) -> dict[tuple[int, int], cp_model.IntVar]:
        """Un bloc est soit au sol, soit empilé exactement sur un seul autre (même empreinte
        x/y et mêmes dimensions de base) — pas de support partiel/multi-blocs (simplification
        assumée, voir notes de complétion de la phase). Le bloc porteur doit être `empilable`
        et ne pas dépasser sa `charge_max_supportee_kg` (arrondie au kg, voir docstring module).
        """
        n = len(self.blocs)
        repose_sur: dict[tuple[int, int], cp_model.IntVar] = {}

        for i in range(n):
            candidats = []
            for j in range(n):
                if i == j:
                    continue
                if not self.blocs[j].empilable:
                    continue
                var = self.model.new_bool_var(f"repose_sur_{i}_{j}")
                repose_sur[(i, j)] = var
                candidats.append(var)

                self.model.add(self.z[i] == self.z[j] + self.dz[j]).OnlyEnforceIf(var)
                self.model.add(self.x[i] == self.x[j]).OnlyEnforceIf(var)
                self.model.add(self.y[i] == self.y[j]).OnlyEnforceIf(var)
                self.model.add(self.dx[i] == self.dx[j]).OnlyEnforceIf(var)
                self.model.add(self.dy[i] == self.dy[j]).OnlyEnforceIf(var)

            au_sol = self.model.new_bool_var(f"au_sol_{i}")
            self.model.add(self.z[i] == 0).OnlyEnforceIf(au_sol)
            self.model.add_exactly_one([au_sol, *candidats])

        for j in range(n):
            porteurs = [
                (i, var) for (i, j2), var in repose_sur.items() if j2 == j
            ]
            if not porteurs:
                continue
            charge_max = self.blocs[j].charge_max_supportee_kg
            assert charge_max is not None
            self.model.add(
                sum(var * _arrondi_kg(self.blocs[i].poids_kg) for i, var in porteurs)
                <= _arrondi_kg(charge_max)
            )

        return repose_sur

    def _definir_objectif(
        self,
        camion: Camion,
        ordre_destinations: list[str] | None,
        sequence_retrait: list[frozenset[str]] | None,
        longueur_camion: int,
        largeur_camion: int,
        repose_sur: dict[tuple[int, int], cp_model.IntVar],
    ) -> None:
        n = len(self.blocs)

        longueur_utilisee = self.model.new_int_var(0, longueur_camion, "longueur_utilisee")
        for i in range(n):
            self.model.add(self.x[i] + self.dx[i] <= longueur_utilisee)

        # Centre de gravité réel (barycentre pondéré, voir phase 9) plutôt qu'une approximation
        # avant/arrière booléenne : le poids total des blocs est une constante connue avant
        # résolution (le moteur place toujours tous les blocs ou renvoie une alerte, jamais un
        # sous-ensemble partiel), donc pas besoin de division par une variable dans le modèle
        # CP-SAT — mais une division par cette constante reste nécessaire pour ramener l'écart
        # à une échelle en cm comparable à `longueur_utilisee` (compacité) : sans elle, l'écart
        # brut (poids × cm) domine largement la compacité dès que le poids total dépasse
        # quelques dizaines de kg, inversant de fait l'ordre de priorité documenté ci-dessus
        # quels que soient les poids relatifs choisis (bug constaté lors de la vérification
        # manuelle de cette phase, corrigé ici). `add_division_equality` accepte une constante
        # entière positive en diviseur — pas besoin d'une variable pour ça.
        poids_total_kg = max(1, sum(_arrondi_kg(b.poids_kg) for b in self.blocs))

        cg_x_numerateur = sum(
            _arrondi_kg(bloc.poids_kg) * (2 * self.x[i] + self.dx[i])
            for i, bloc in enumerate(self.blocs)
        )
        cible_x = poids_total_kg * longueur_camion
        borne_x = poids_total_kg * longueur_camion
        diff_cg_x = self.model.new_int_var(-borne_x, borne_x, "diff_cg_x")
        self.model.add(diff_cg_x == cg_x_numerateur - cible_x)
        abs_cg_x_brut = self.model.new_int_var(0, borne_x, "abs_cg_x_brut")
        self.model.add_abs_equality(abs_cg_x_brut, diff_cg_x)
        abs_cg_x = self.model.new_int_var(0, longueur_camion, "abs_cg_x_cm")
        self.model.add_division_equality(abs_cg_x, abs_cg_x_brut, poids_total_kg)

        cg_y_numerateur = sum(
            _arrondi_kg(bloc.poids_kg) * (2 * self.y[i] + self.dy[i])
            for i, bloc in enumerate(self.blocs)
        )
        cible_y = poids_total_kg * largeur_camion
        borne_y = poids_total_kg * largeur_camion
        diff_cg_y = self.model.new_int_var(-borne_y, borne_y, "diff_cg_y")
        self.model.add(diff_cg_y == cg_y_numerateur - cible_y)
        abs_cg_y_brut = self.model.new_int_var(0, borne_y, "abs_cg_y_brut")
        self.model.add_abs_equality(abs_cg_y_brut, diff_cg_y)
        abs_cg_y = self.model.new_int_var(0, largeur_camion, "abs_cg_y_cm")
        self.model.add_division_equality(abs_cg_y, abs_cg_y_brut, poids_total_kg)

        termes_objectif: list[cp_model.LinearExprT] = [
            POIDS_OBJECTIF_COMPACITE * longueur_utilisee,
            POIDS_OBJECTIF_CENTRE_GRAVITE_LONGITUDINAL * abs_cg_x,
            POIDS_OBJECTIF_CENTRE_GRAVITE_TRANSVERSAL * abs_cg_y,
        ]
        termes_objectif.extend(self._ponderer_essieux(camion, longueur_camion))

        # `sequence_retrait` (bloc par bloc, mission — voir phase 11) prime sur
        # `ordre_destinations` (texte, ad hoc — voir docs/optimization.md) : les deux sont
        # mutuellement exclusifs en pratique, un calcul dérivé d'une mission ne fournit plus
        # `ordre_destinations`.
        if sequence_retrait is not None:
            rang_par_bloc = {
                bloc_id: idx for idx, groupe in enumerate(sequence_retrait) for bloc_id in groupe
            }
            terme = self._score_profondeur_par_rang(rang_par_bloc)
            if terme is not None:
                termes_objectif.append(POIDS_OBJECTIF_ANTI_MANUTENTION * terme)
        elif ordre_destinations:
            rang_destination = {
                destination: idx for idx, destination in enumerate(ordre_destinations)
            }
            rang_par_bloc = {
                bloc.id: rang_destination[bloc.destination]
                for bloc in self.blocs
                if bloc.destination in rang_destination
            }
            terme = self._score_profondeur_par_rang(rang_par_bloc)
            if terme is not None:
                termes_objectif.append(POIDS_OBJECTIF_ORDRE_DECHARGEMENT * terme)

        self.model.minimize(sum(termes_objectif))

    def _score_profondeur_par_rang(
        self, rang_par_bloc: dict[str, int]
    ) -> cp_model.LinearExprT | None:
        """Poids croissant avec le rang : un rang tardif (idx élevé, retiré tard) est pénalisé
        plus fort pour un x grand, le poussant vers le fond (x=0) — il doit être chargé en
        premier, donc profond, pour être retiré en dernier (LIFO). Un rang précoce (idx=0,
        poids nul pour ce terme) est libre de rester côté porte, chargé en dernier et donc
        retiré en premier — limite les cas où retirer un bloc obligerait à en déplacer un
        autre resté plus longtemps à bord (voir phase 11). Partagé par `sequence_retrait`
        (bloc par bloc) et `ordre_destinations` (texte), seule la construction de
        `rang_par_bloc` diffère entre les deux.
        """
        termes = [
            rang_par_bloc[bloc.id] * self.x[i]
            for i, bloc in enumerate(self.blocs)
            if bloc.id in rang_par_bloc
        ]
        if not termes:
            return None
        somme = termes[0]
        for terme in termes[1:]:
            somme = somme + terme
        return somme

    def _ponderer_essieux(
        self, camion: Camion, longueur_camion: int
    ) -> list[cp_model.LinearExprT]:
        """Termes d'objectif encourageant le solveur à respecter les essieux déclarés — jamais
        une contrainte (voir phase 9, `Essieu` : c'est une estimation indicative, pas une
        vérité terrain). Renvoie une liste vide si `camion.essieux` est vide (comportement
        alors strictement inchangé pour tout camion sans essieux déclarés).

        Modèle par zones : le camion est découpé en zones délimitées par les points milieu
        entre essieux consécutifs, et le poids d'un bloc est affecté à la zone où tombe son
        centre (évite de modéliser une poutre à appuis multiples, statiquement indéterminée
        dès 3 essieux, sans données réelles pour la calibrer). Chaque zone au-delà de sa
        charge déclarée pénalise l'objectif proportionnellement au dépassement, sans jamais
        l'interdire (pas de contrainte `<=`, seulement une borne inférieure sur l'excès —
        volontairement toujours satisfiable).

        L'excès (en kg) est ramené à une échelle en cm (proportion de `poids_max_kg` du
        camion, rapportée à `longueur_camion`) avant pondération — même raison que pour le
        centre de gravité (voir `_definir_objectif`) : sans cette normalisation, un excès en
        kg peut dominer ou être éclipsé par la compacité (en cm) de façon arbitraire selon
        l'ordre de grandeur des poids en jeu, ce qui viderait le poids d'objectif de son sens.
        """
        essieux = sorted(camion.essieux, key=lambda e: e.position_cm)
        if not essieux:
            return []

        n = len(self.blocs)
        borne_kg = max(1, sum(_arrondi_kg(b.poids_kg) for b in self.blocs))
        poids_max_kg_camion = max(1, _arrondi_kg(camion.poids_max_kg))

        def _normaliser_cm(exces_kg: cp_model.IntVar, nom: str) -> cp_model.IntVar:
            exces_cm = self.model.new_int_var(0, longueur_camion, nom)
            self.model.add_division_equality(
                exces_cm, exces_kg * longueur_camion, poids_max_kg_camion
            )
            return exces_cm

        if len(essieux) == 1:
            charge_totale_kg = sum(_arrondi_kg(b.poids_kg) for b in self.blocs)
            exces = self.model.new_int_var(0, borne_kg, "exces_essieu_0")
            self.model.add(exces >= charge_totale_kg - _arrondi_kg(essieux[0].charge_max_kg))
            exces_cm = _normaliser_cm(exces, "exces_essieu_0_cm")
            return [POIDS_OBJECTIF_EQUILIBRE_ESSIEUX * exces_cm]

        # Seuils doublés (repère `2*x+dx` déjà utilisé ailleurs) pour comparer sans division :
        # `seuils2[t]` sépare la zone de l'essieu t de celle de l'essieu t+1.
        seuils2 = [
            _arrondi_cm(essieux[t].position_cm) + _arrondi_cm(essieux[t + 1].position_cm)
            for t in range(len(essieux) - 1)
        ]

        contributions: list[list[tuple[int, cp_model.IntVar]]] = [[] for _ in essieux]
        for i in range(n):
            centre2 = 2 * self.x[i] + self.dx[i]
            depasse = []
            for t, seuil2 in enumerate(seuils2):
                var = self.model.new_bool_var(f"essieu_depasse_{i}_{t}")
                self.model.add(centre2 >= seuil2).OnlyEnforceIf(var)
                self.model.add(centre2 < seuil2).OnlyEnforceIf(var.Not())
                depasse.append(var)
            zone = sum(depasse)  # nombre de seuils dépassés = index de la zone (0..len-1)
            for k in range(len(essieux)):
                appartient = self.model.new_bool_var(f"essieu_{k}_bloc_{i}")
                self.model.add(zone == k).OnlyEnforceIf(appartient)
                self.model.add(zone != k).OnlyEnforceIf(appartient.Not())
                contributions[k].append((i, appartient))

        termes: list[cp_model.LinearExprT] = []
        for k, essieu in enumerate(essieux):
            charge_zone: cp_model.LinearExprT = sum(
                var * _arrondi_kg(self.blocs[i].poids_kg) for i, var in contributions[k]
            )
            exces = self.model.new_int_var(0, borne_kg, f"exces_essieu_{k}")
            self.model.add(exces >= charge_zone - _arrondi_kg(essieu.charge_max_kg))
            exces_cm = _normaliser_cm(exces, f"exces_essieu_{k}_cm")
            termes.append(POIDS_OBJECTIF_EQUILIBRE_ESSIEUX * exces_cm)
        return termes

    def extraire_positions(self, solveur: cp_model.CpSolver) -> dict[str, PositionBloc]:
        positions: dict[str, PositionBloc] = {}
        for i, bloc in enumerate(self.blocs):
            positions[bloc.id] = PositionBloc(
                x_cm=float(solveur.Value(self.x[i])),
                y_cm=float(solveur.Value(self.y[i])),
                z_cm=float(solveur.Value(self.z[i])),
                longueur_cm=float(solveur.Value(self.dx[i])),
                largeur_cm=float(solveur.Value(self.dy[i])),
                hauteur_cm=float(solveur.Value(self.dz[i])),
            )
        return positions


def _chevauchent(a: PositionBloc, b: PositionBloc) -> bool:
    separes_x = a.x_cm + a.longueur_cm <= b.x_cm or b.x_cm + b.longueur_cm <= a.x_cm
    separes_y = a.y_cm + a.largeur_cm <= b.y_cm or b.y_cm + b.largeur_cm <= a.y_cm
    separes_z = a.z_cm + a.hauteur_cm <= b.z_cm or b.z_cm + b.hauteur_cm <= a.z_cm
    return not (separes_x or separes_y or separes_z)


def _valider_solution_ou_lever(
    blocs: list[Bloc], camion: Camion, positions: dict[str, PositionBloc], marge_cm: float
) -> None:
    """Revalidation post-solveur systématique (development-rules.md) : ne jamais faire
    confiance aveuglément à la sortie du solveur. Toute violation ici signale un bug du
    modèle CP-SAT, pas un cas métier — d'où `PlacementInterneError` plutôt qu'une alerte.
    Revalide contre les mêmes bornes réduites par la marge de sécurité que celles imposées
    au solveur (voir `dimensions_utiles`/`porte_utile`), pas les dimensions déclarées brutes.
    Les bornes sont arrondies au centimètre comme lors de la construction du modèle CP-SAT
    (voir `_arrondi_cm`), pour ne pas rejeter à tort une solution qui respecte exactement la
    borne entière transmise au solveur.
    """
    longueur_utile, largeur_utile, hauteur_utile = (
        float(_arrondi_cm(d)) for d in dimensions_utiles(camion, marge_cm)
    )
    largeur_porte_utile, hauteur_porte_utile = (
        float(_arrondi_cm(d)) for d in porte_utile(camion, marge_cm)
    )

    for bloc in blocs:
        position = positions[bloc.id]
        if not (
            0 <= position.x_cm
            and position.x_cm + position.longueur_cm <= longueur_utile
            and 0 <= position.y_cm
            and position.y_cm + position.largeur_cm <= largeur_utile
            and 0 <= position.z_cm
            and position.z_cm + position.hauteur_cm <= hauteur_utile
        ):
            raise PlacementInterneError(f"Le bloc {bloc.id} sort du volume utile du camion.")

        if position.largeur_cm > largeur_porte_utile or (
            position.hauteur_cm > hauteur_porte_utile
        ):
            raise PlacementInterneError(f"Le bloc {bloc.id} ne passerait pas par la porte.")

        dims_orientees = {
            tuple(round(d) for d in orientation)
            for orientation in orientations_possibles(bloc)
        }
        if (
            round(position.longueur_cm),
            round(position.largeur_cm),
            round(position.hauteur_cm),
        ) not in dims_orientees:
            raise PlacementInterneError(f"Le bloc {bloc.id} a une orientation invalide.")

    blocs_par_id = {bloc.id: bloc for bloc in blocs}
    ids = list(positions)
    for a_idx in range(len(ids)):
        for b_idx in range(a_idx + 1, len(ids)):
            if _chevauchent(positions[ids[a_idx]], positions[ids[b_idx]]):
                raise PlacementInterneError(
                    f"Les blocs {ids[a_idx]} et {ids[b_idx]} se chevauchent."
                )

    charge_recue: dict[str, float] = {bloc_id: 0.0 for bloc_id in positions}
    for bloc in blocs:
        position = positions[bloc.id]
        if position.z_cm == 0:
            continue
        porteur_id = next(
            (
                autre.id
                for autre in blocs
                if autre.id != bloc.id
                and positions[autre.id].z_cm + positions[autre.id].hauteur_cm == position.z_cm
                and positions[autre.id].x_cm == position.x_cm
                and positions[autre.id].y_cm == position.y_cm
            ),
            None,
        )
        if porteur_id is None:
            raise PlacementInterneError(f"Le bloc {bloc.id} n'est ni au sol ni supporté.")
        porteur = blocs_par_id[porteur_id]
        if not porteur.empilable:
            raise PlacementInterneError(
                f"Le bloc {bloc.id} repose sur {porteur_id} qui n'est pas empilable."
            )
        charge_recue[porteur_id] += bloc.poids_kg

    for bloc_id, charge in charge_recue.items():
        porteur = blocs_par_id[bloc_id]
        charge_max = porteur.charge_max_supportee_kg
        if charge_max is not None and charge > charge_max:
            raise PlacementInterneError(
                f"Le bloc {bloc_id} supporte {charge} kg pour {charge_max} kg max."
            )


def _avertissements_essieux(
    blocs: list[Bloc], camion: Camion, positions: dict[str, PositionBloc]
) -> tuple[AvertissementPlacement, ...]:
    """Vérification indicative et non bloquante (voir phase 9) : recalcule, sur les positions
    finales du plan retenu, la même approximation par zones que `_ModeleCpSat._ponderer_essieux`
    (mêmes arrondis, pour rester cohérente avec les seuils utilisés côté solveur). Ne lève
    jamais d'erreur et n'affecte jamais `PlanPlacement.faisable` — un dépassement détecté ici
    est une information pour la personne sur le terrain, jamais un motif de rejet du plan.
    """
    essieux = sorted(camion.essieux, key=lambda e: e.position_cm)
    if not essieux:
        return ()

    seuils2 = [
        _arrondi_cm(essieux[t].position_cm) + _arrondi_cm(essieux[t + 1].position_cm)
        for t in range(len(essieux) - 1)
    ]

    charge_par_essieu = [0] * len(essieux)
    for bloc in blocs:
        position = positions[bloc.id]
        centre2 = round(2 * position.x_cm + position.longueur_cm)
        zone = sum(1 for seuil2 in seuils2 if centre2 >= seuil2)
        charge_par_essieu[zone] += _arrondi_kg(bloc.poids_kg)

    avertissements = []
    for essieu, charge_kg in zip(essieux, charge_par_essieu, strict=True):
        charge_max_kg = _arrondi_kg(essieu.charge_max_kg)
        if charge_kg > charge_max_kg:
            avertissements.append(
                AvertissementPlacement(
                    type=TypeAvertissementPlacement.ESSIEU_CHARGE_ELEVEE,
                    message=(
                        f"Estimation indicative : l'essieu à {essieu.position_cm:g}cm "
                        f"porterait environ {charge_kg}kg (déclaré {essieu.charge_max_kg:g}kg "
                        "max) — cette approximation ne bloque jamais un plan, à vérifier sur "
                        "le terrain si besoin."
                    ),
                )
            )
    return tuple(avertissements)


def _memes_couloir(a: PositionBloc, b: PositionBloc) -> bool:
    """Deux blocs se gênent-ils en y/z (x ignoré) — même "couloir" vers la porte ?"""
    chevauche_y = a.y_cm < b.y_cm + b.largeur_cm and b.y_cm < a.y_cm + a.largeur_cm
    chevauche_z = a.z_cm < b.z_cm + b.hauteur_cm and b.z_cm < a.z_cm + a.hauteur_cm
    return chevauche_y and chevauche_z


def _est_pose_sur(dessus: PositionBloc, dessous: PositionBloc) -> bool:
    """`dessus` repose-t-il directement sur `dessous` — même empreinte x/y, z contigus ?"""
    return (
        dessus.z_cm == dessous.z_cm + dessous.hauteur_cm
        and dessus.x_cm == dessous.x_cm
        and dessus.y_cm == dessous.y_cm
    )


def _avertissements_manutention(
    blocs: list[Bloc],
    positions: dict[str, PositionBloc],
    sequence_retrait: list[frozenset[str]],
) -> tuple[AvertissementPlacement, ...]:
    """Vérification indicative et non bloquante (voir
    [phase 11](../docs/phase/phase-11-rejeu-trajet.md)) : détecte, sur les positions finales
    du plan retenu, les cas où retirer un bloc plus tôt obligerait à déplacer un autre bloc
    resté plus longtemps à bord — soit parce qu'il lui bloque le passage vers la porte
    (inversion latérale, même couloir y/z), soit parce qu'il repose dessus (inversion
    verticale). N'affecte jamais `PlanPlacement.faisable` : la marge de manœuvre réelle dans
    un chargement complet est toujours un peu différente de cette estimation géométrique
    simplifiée — un avertissement par bloc bloqué (le premier bloqueur trouvé), pas une liste
    exhaustive de tous les blocages possibles.
    """
    rang_par_bloc = {
        bloc_id: idx for idx, groupe in enumerate(sequence_retrait) for bloc_id in groupe
    }
    blocs_notes = [b for b in blocs if b.id in rang_par_bloc]

    avertissements: list[AvertissementPlacement] = []
    deja_signales: set[str] = set()
    for bloc_tot, bloc_tard in itertools.combinations(blocs_notes, 2):
        rang_tot, rang_tard = rang_par_bloc[bloc_tot.id], rang_par_bloc[bloc_tard.id]
        if rang_tot == rang_tard:
            continue
        if rang_tot > rang_tard:
            bloc_tot, bloc_tard = bloc_tard, bloc_tot
        if bloc_tot.id in deja_signales:
            continue
        pos_tot, pos_tard = positions[bloc_tot.id], positions[bloc_tard.id]

        bloque_lateralement = _memes_couloir(pos_tot, pos_tard) and (
            pos_tard.x_cm >= pos_tot.x_cm + pos_tot.longueur_cm
        )
        bloque_verticalement = _est_pose_sur(pos_tard, pos_tot)

        if bloque_lateralement or bloque_verticalement:
            deja_signales.add(bloc_tot.id)
            avertissements.append(
                AvertissementPlacement(
                    type=TypeAvertissementPlacement.MANUTENTION_INTERMEDIAIRE_REQUISE,
                    message=(
                        f"Estimation indicative : le bloc {bloc_tot.id} devra probablement "
                        f"être déplacé pour libérer {bloc_tard.id}, qui reste à bord plus "
                        "longtemps — la marge de manœuvre dans un chargement complet est "
                        "limitée, à anticiper si possible."
                    ),
                )
            )
    return tuple(avertissements)


def _ordre_chargement(positions: dict[str, PositionBloc]) -> tuple[str, ...]:
    """Ordre de chargement physique : du plus profond dans le camion (x=0, le fond, chargé en
    premier) au plus proche de la porte (x le plus grand, chargé en dernier, donc déchargé en
    premier — cohérent avec la règle LIFO de docs/optimization.md). À empreinte égale, la
    base d'un empilement est nécessairement chargée avant ce qui repose dessus (z croissant).
    """
    return tuple(
        bloc_id
        for bloc_id, _ in sorted(
            positions.items(), key=lambda item: (item[1].x_cm, item[1].z_cm)
        )
    )
