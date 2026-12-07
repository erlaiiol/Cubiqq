"""Visualisation d'un plan de chargement (Phase 3) : vues SVG, séquence de chargement lisible,
alertes formatées. Indépendant de toute UI/client (voir [architecture.md](../docs/architecture.md))
— consommable en dehors de Flutter (export SVG, script de démo, tests).

Prend directement en entrée les types de sortie des phases précédentes (`PlanPlacement`,
`Camion`, `Alerte`, `AlertePlacement`) : aucun format intermédiaire séparé n'était nécessaire,
ces structures contiennent déjà tout ce qu'il faut pour être rendues (voir
[phase-4](../docs/phase/phase-4-visualisation.md)).
"""

from __future__ import annotations

import colorsys
from collections.abc import Iterable
from xml.sax.saxutils import escape

from engine.assignment import Alerte, TypeAlerte
from engine.models import Bloc, Camion
from engine.placement import AlertePlacement, PlanPlacement, PositionBloc

# Palette de teintes candidates réparties uniformément sur le cercle chromatique (voir
# `assigner_couleurs`). 16 offre une bonne diversité visuelle sans viser une résolution de
# couleur inutile pour un usage "lu en un coup d'œil" (voir docs/vision.md, exigence de
# simplicité) — un bloc avec plus de 16 voisins reste correctement coloré, juste avec moins
# de marge entre teintes proches.
_NB_TEINTES_CANDIDATES = 16
_SATURATION = 0.65
_LUMINOSITE = 0.55
_TOLERANCE_CONTACT_CM = 0.5

_TAILLE_POLICE_CM = 10.0
_COULEUR_TRAIT = "#333333"
_COULEUR_CONTOUR_CAMION = "#000000"


def _intervalles_se_touchent(a0: float, a1: float, b0: float, b1: float, tolerance: float) -> bool:
    return abs(a1 - b0) <= tolerance or abs(b1 - a0) <= tolerance


def _intervalles_chevauchent(a0: float, a1: float, b0: float, b1: float) -> bool:
    return a0 < b1 and b0 < a1


def _blocs_se_touchent(
    a: PositionBloc, b: PositionBloc, tolerance_cm: float = _TOLERANCE_CONTACT_CM
) -> bool:
    """Deux blocs sont adjacents s'ils se touchent (à la tolérance près) sur un axe tout en se
    chevauchant sur les deux autres — c'est-à-dire visuellement côte à côte ou l'un sur l'autre
    dans le camion (contact plein sur une face, pas seulement une arête ou un coin).
    """
    x_a, x_b = (a.x_cm, a.x_cm + a.longueur_cm), (b.x_cm, b.x_cm + b.longueur_cm)
    y_a, y_b = (a.y_cm, a.y_cm + a.largeur_cm), (b.y_cm, b.y_cm + b.largeur_cm)
    z_a, z_b = (a.z_cm, a.z_cm + a.hauteur_cm), (b.z_cm, b.z_cm + b.hauteur_cm)

    touche_x = (
        _intervalles_se_touchent(*x_a, *x_b, tolerance_cm)
        and _intervalles_chevauchent(*y_a, *y_b)
        and _intervalles_chevauchent(*z_a, *z_b)
    )
    touche_y = (
        _intervalles_se_touchent(*y_a, *y_b, tolerance_cm)
        and _intervalles_chevauchent(*x_a, *x_b)
        and _intervalles_chevauchent(*z_a, *z_b)
    )
    touche_z = (
        _intervalles_se_touchent(*z_a, *z_b, tolerance_cm)
        and _intervalles_chevauchent(*x_a, *x_b)
        and _intervalles_chevauchent(*y_a, *y_b)
    )
    return touche_x or touche_y or touche_z


def _graphe_adjacence(positions: dict[str, PositionBloc]) -> dict[str, set[str]]:
    ids = list(positions)
    adjacence: dict[str, set[str]] = {bloc_id: set() for bloc_id in ids}
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if _blocs_se_touchent(positions[ids[i]], positions[ids[j]]):
                adjacence[ids[i]].add(ids[j])
                adjacence[ids[j]].add(ids[i])
    return adjacence


def _ecart_teinte(h1: float, h2: float) -> float:
    diff = abs(h1 - h2) % 360.0
    return min(diff, 360.0 - diff)


def _hsl_vers_hex(teinte_deg: float, saturation: float, luminosite: float) -> str:
    r, g, b = colorsys.hls_to_rgb(teinte_deg / 360.0, luminosite, saturation)
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def assigner_couleurs(positions: dict[str, PositionBloc]) -> dict[str, str]:
    """Assigne une couleur arbitraire à chaque bloc, en maximisant l'écart de teinte entre
    blocs adjacents (voir `_blocs_se_touchent`) pour que le schéma reste lisible en un coup
    d'œil (voir docs/vision.md). Les couleurs elles-mêmes n'ont aucune signification métier —
    seul l'écart entre blocs voisins compte.

    Heuristique gloutonne classique de coloration de graphe : les blocs sont traités par
    nombre de voisins décroissant (les plus contraints d'abord), et chaque bloc reçoit, parmi
    des teintes candidates régulièrement réparties sur le cercle chromatique, celle qui
    maximise l'écart minimal avec les voisins déjà coloriés. Ne garantit pas un écart minimal
    dans l'absolu (un bloc à plus de 16 voisins simultanés partagera nécessairement des teintes
    proches), mais reste le meilleur choix disponible à chaque étape.
    """
    if not positions:
        return {}

    adjacence = _graphe_adjacence(positions)
    ids_tries = sorted(positions, key=lambda bloc_id: (-len(adjacence[bloc_id]), bloc_id))
    candidats = [360.0 * k / _NB_TEINTES_CANDIDATES for k in range(_NB_TEINTES_CANDIDATES)]

    teintes: dict[str, float] = {}
    for bloc_id in ids_tries:
        teintes_voisines = [teintes[v] for v in adjacence[bloc_id] if v in teintes]
        if not teintes_voisines:
            teinte = candidats[0]
        else:
            teinte = max(
                candidats, key=lambda h: min(_ecart_teinte(h, v) for v in teintes_voisines)
            )
        teintes[bloc_id] = teinte

    return {
        bloc_id: _hsl_vers_hex(teinte, _SATURATION, _LUMINOSITE)
        for bloc_id, teinte in teintes.items()
    }


def sequence_chargement(plan: PlanPlacement) -> list[str]:
    """Séquence de chargement lisible, dans l'ordre où charger chaque bloc (voir
    `PlanPlacement.ordre_chargement`) — une ligne d'action par bloc, prête à afficher.
    """
    return [
        (
            f"{i}. Charger {bloc_id} en position "
            f"(x={plan.positions[bloc_id].x_cm:g}cm, "
            f"y={plan.positions[bloc_id].y_cm:g}cm, "
            f"z={plan.positions[bloc_id].z_cm:g}cm)"
        )
        for i, bloc_id in enumerate(plan.ordre_chargement, start=1)
    ]


def expliquer_positions(
    blocs: list[Bloc],
    camion: Camion,
    plan: PlanPlacement,
    sequence_retrait: list[frozenset[str]] | None = None,
) -> dict[str, str]:
    """Explication textuelle courte du placement de chaque bloc, générée a posteriori à partir
    de faits déjà connus (profondeur dans le camion, rang de retrait, empilement) — voir
    [phase 11](../docs/phase/phase-11-rejeu-trajet.md). Ce n'est pas une vraie traçabilité du
    solveur (CP-SAT n'expose pas nativement "pourquoi" telle position précise a été choisie) :
    une reconstruction plausible et honnête, jamais une donnée fabriquée sur des critères non
    utilisés par le moteur.
    """
    if not plan.positions:
        return {}

    # Ignore les groupes vides (ex. l'étape "Départ" ou un déchargement sans blocs restants,
    # voir phase 11) : ne compter que les retraits qui déplacent réellement des blocs évite un
    # message trompeur du type "2ᵉ groupe sur 3" quand un seul de ces groupes est significatif.
    groupes_non_vides = [groupe for groupe in (sequence_retrait or []) if groupe]
    rang_par_bloc = {
        bloc_id: idx for idx, groupe in enumerate(groupes_non_vides) for bloc_id in groupe
    }
    nb_rangs = len(groupes_non_vides)

    # Support d'empilement déduit des positions — même détection que la revalidation du
    # placement (`engine.placement._valider_solution_ou_lever`), pas de nouvel état à tenir.
    porteur_de: dict[str, str] = {}
    porte_par: dict[str, list[str]] = {}
    for bloc_id, position in plan.positions.items():
        if position.z_cm == 0:
            continue
        for autre_id, autre_position in plan.positions.items():
            if (
                autre_id != bloc_id
                and autre_position.z_cm + autre_position.hauteur_cm == position.z_cm
                and autre_position.x_cm == position.x_cm
                and autre_position.y_cm == position.y_cm
            ):
                porteur_de[bloc_id] = autre_id
                porte_par.setdefault(autre_id, []).append(bloc_id)
                break

    explications: dict[str, str] = {}
    for bloc in blocs:
        position_bloc = plan.positions.get(bloc.id)
        if position_bloc is None:
            continue
        position = position_bloc

        phrases: list[str] = []
        if bloc.id in rang_par_bloc and nb_rangs > 1:
            rang = rang_par_bloc[bloc.id]
            if rang == 0:
                phrases.append("chargé côté porte, premier bloc à retirer de la tournée")
            elif rang == nb_rangs - 1:
                phrases.append("chargé en profondeur, dernier bloc à retirer de la tournée")
            else:
                phrases.append(
                    f"chargé à mi-profondeur ({rang + 1}ᵉ groupe de blocs à retirer sur {nb_rangs})"
                )
        else:
            fond = position.x_cm <= camion.longueur_int_cm / 2
            phrases.append(
                "positionné au fond du camion pour maximiser le remplissage"
                if fond
                else "positionné côté porte pour maximiser le remplissage"
            )

        if bloc.id in porteur_de:
            phrases.append(f"repose sur {porteur_de[bloc.id]}")
        if bloc.id in porte_par:
            phrases.append(f"porte {', '.join(porte_par[bloc.id])}")

        texte = "; ".join(phrases)
        explications[bloc.id] = texte[0].upper() + texte[1:] + "."

    return explications


_PRIORITE_ALERTE_AFFECTATION: dict[TypeAlerte, int] = {
    TypeAlerte.CAMION_SURCHARGE_POIDS: 0,
    TypeAlerte.CAMION_SURCHARGE_VOLUME: 0,
    TypeAlerte.BLOC_TROP_GRAND: 1,
    TypeAlerte.BLOC_NON_AFFECTE: 2,
    TypeAlerte.BLOC_INCONNU: 3,
    TypeAlerte.CAMION_INCONNU: 3,
}
_PRIORITE_ALERTE_PLACEMENT = 0
_PRIORITE_DEFAUT = 9


def formater_alertes(
    alertes_affectation: Iterable[Alerte] = (),
    alertes_placement: Iterable[AlertePlacement] = (),
) -> list[str]:
    """Fusionne et priorise les alertes des phases 2 et 3 en une liste de messages prête à
    afficher, la plus critique en premier (surcharge poids/volume et échec de placement avant
    les problèmes de faisabilité individuels, eux-mêmes avant les références inconnues).
    """
    entrees = [
        (_PRIORITE_ALERTE_AFFECTATION.get(alerte.type, _PRIORITE_DEFAUT), alerte.message)
        for alerte in alertes_affectation
    ]
    entrees += [(_PRIORITE_ALERTE_PLACEMENT, alerte.message) for alerte in alertes_placement]
    entrees.sort(key=lambda entree: entree[0])
    return [message for _, message in entrees]


def _groupes_par_empreinte(
    plan: PlanPlacement,
) -> dict[tuple[float, float], list[str]]:
    groupes: dict[tuple[float, float], list[str]] = {}
    for bloc_id, position in plan.positions.items():
        groupes.setdefault((position.x_cm, position.y_cm), []).append(bloc_id)
    for ids in groupes.values():
        ids.sort(key=lambda bloc_id: plan.positions[bloc_id].z_cm)
    return groupes


def rendu_vue_dessus(
    camion: Camion, plan: PlanPlacement, couleurs: dict[str, str] | None = None
) -> str:
    """Vue du dessus (plan de sol) : projection XY, empreinte de chaque bloc avec son
    identifiant. Les blocs empilés à la même empreinte (x, y) sont dessinés en rectangles
    imbriqués (le plus haut, plus petit, au centre) pour rester tous visibles et lisibles —
    voir [phase-4](../docs/phase/phase-4-visualisation.md), "empilements visibles" étant par
    ailleurs le rôle principal de `rendu_vue_arriere`.
    """
    couleurs = couleurs if couleurs is not None else assigner_couleurs(plan.positions)
    ordre_index = {bloc_id: i for i, bloc_id in enumerate(plan.ordre_chargement, start=1)}

    elements = [
        f'<rect x="0" y="0" width="{camion.longueur_int_cm:g}" '
        f'height="{camion.largeur_int_cm:g}" fill="none" '
        f'stroke="{_COULEUR_CONTOUR_CAMION}" stroke-width="1"/>'
    ]

    inset_cm = _TAILLE_POLICE_CM * 0.3
    for (x, y), ids_empiles in _groupes_par_empreinte(plan).items():
        for niveau, bloc_id in enumerate(ids_empiles):
            position = plan.positions[bloc_id]
            marge = inset_cm * niveau
            largeur = max(position.longueur_cm - 2 * marge, position.longueur_cm * 0.2)
            hauteur = max(position.largeur_cm - 2 * marge, position.largeur_cm * 0.2)
            cx, cy = x + position.longueur_cm / 2, y + position.largeur_cm / 2
            elements.append(
                _rect_et_label(
                    cx, cy, largeur, hauteur, bloc_id, ordre_index[bloc_id], couleurs[bloc_id]
                )
            )

    return _enveloppe_svg(camion.longueur_int_cm, camion.largeur_int_cm, elements)


def rendu_vue_arriere(
    camion: Camion, plan: PlanPlacement, couleurs: dict[str, str] | None = None
) -> str:
    """Vue arrière : coupe verticale (projection YZ) telle que vue en ouvrant les portes du
    camion. Les blocs sont dessinés du fond vers la porte (x croissant, voir `PositionBloc`) :
    un bloc plus proche de la porte est peint par-dessus ceux qui sont derrière lui à la même
    position (y, z), ce qui donne l'occlusion correcte sans calcul de visibilité dédié — c'est
    aussi ce qui rend les empilements visibles (un bloc à z>0 apparaît au-dessus de son
    support).
    """
    couleurs = couleurs if couleurs is not None else assigner_couleurs(plan.positions)
    ordre_index = {bloc_id: i for i, bloc_id in enumerate(plan.ordre_chargement, start=1)}
    hauteur_camion = camion.hauteur_int_cm

    elements = [
        f'<rect x="0" y="0" width="{camion.largeur_int_cm:g}" '
        f'height="{hauteur_camion:g}" fill="none" '
        f'stroke="{_COULEUR_CONTOUR_CAMION}" stroke-width="1"/>'
    ]

    blocs_tries = sorted(plan.positions.items(), key=lambda item: item[1].x_cm)
    for bloc_id, position in blocs_tries:
        cy_bas = hauteur_camion - position.z_cm
        cy = cy_bas - position.hauteur_cm / 2
        cx = position.y_cm + position.largeur_cm / 2
        elements.append(
            _rect_et_label(
                cx,
                cy,
                position.largeur_cm,
                position.hauteur_cm,
                bloc_id,
                ordre_index[bloc_id],
                couleurs[bloc_id],
            )
        )

    return _enveloppe_svg(camion.largeur_int_cm, hauteur_camion, elements)


def _rect_et_label(
    cx: float, cy: float, largeur: float, hauteur: float, bloc_id: str, ordre: int, couleur: str
) -> str:
    x, y = cx - largeur / 2, cy - hauteur / 2
    id_echappe = escape(bloc_id)
    return (
        f'<g>'
        f'<rect x="{x:g}" y="{y:g}" width="{largeur:g}" height="{hauteur:g}" '
        f'fill="{couleur}" stroke="{_COULEUR_TRAIT}" stroke-width="0.5"/>'
        f'<text x="{cx:g}" y="{cy:g}" font-size="{_TAILLE_POLICE_CM:g}" '
        f'text-anchor="middle" dominant-baseline="middle" fill="#000000">'
        f"{id_echappe} #{ordre}</text>"
        f"</g>"
    )


def _enveloppe_svg(largeur: float, hauteur: float, elements: list[str]) -> str:
    corps = "".join(elements)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {largeur:g} {hauteur:g}">{corps}</svg>'
    )
