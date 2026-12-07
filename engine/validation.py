"""Vérification des contraintes dures liées au chargement d'un `Bloc` dans un `Camion`.

Ne couvre que les contraintes vérifiables sur un bloc pris isolément
(dimensions, volume, poids) — voir [docs/optimization.md](../docs/optimization.md).
L'agrégation sur plusieurs blocs relève de la phase 2 (moteur d'affectation),
le placement réel des blocs les uns par rapport aux autres de la phase 3.
"""

from __future__ import annotations

from itertools import permutations

from engine.models import Bloc, Camion

# Marge de sécurité par défaut : la réalité terrain (mesures approximatives, tolérances de
# fabrication, arrimage) est toujours un peu moins favorable que les dimensions théoriques
# saisies. Ces valeurs par défaut sont volontairement retirées de la capacité déclarée du
# camion (jamais ajoutées aux blocs, qui peuvent être de tailles très variées) — un choix
# métier documenté ici plutôt qu'un champ supplémentaire à saisir par l'utilisateur (voir
# docs/product.md, exigence de simplicité de saisie). Ajustables via les paramètres des
# fonctions ci-dessous (ex. `marge_cm=0.0` pour désactiver, utile en test).
MARGE_SECURITE_CM_DEFAUT = 2.0
MARGE_SECURITE_VOLUME_RATIO_DEFAUT = 0.97


def dimensions_utiles(
    camion: Camion, marge_cm: float = MARGE_SECURITE_CM_DEFAUT
) -> tuple[float, float, float]:
    """Dimensions intérieures du camion après application de la marge de sécurité.

    Ne descend jamais sous zéro (un camion dont une dimension est déjà inférieure à la
    marge devient, sans surprise, indisponible pour tout bloc sur cet axe).
    """
    return (
        max(0.0, camion.longueur_int_cm - marge_cm),
        max(0.0, camion.largeur_int_cm - marge_cm),
        max(0.0, camion.hauteur_int_cm - marge_cm),
    )


def porte_utile(
    camion: Camion, marge_cm: float = MARGE_SECURITE_CM_DEFAUT
) -> tuple[float, float]:
    """Dimensions de la porte du camion (largeur, hauteur) après marge de sécurité."""
    return (
        max(0.0, camion.largeur_porte_cm - marge_cm),
        max(0.0, camion.hauteur_porte_cm - marge_cm),
    )


def volume_utile_avec_marge(
    camion: Camion, marge_volume_ratio: float = MARGE_SECURITE_VOLUME_RATIO_DEFAUT
) -> float:
    """Volume utile du camion après application de la marge de sécurité (voir
    `MARGE_SECURITE_VOLUME_RATIO_DEFAUT`) : une fraction du volume déclaré, jamais le volume
    déclaré en totalité, pour absorber l'espace perdu en pratique (calage, arrimage, formes
    non parfaitement cubiques).
    """
    assert camion.volume_utile_m3 is not None
    return camion.volume_utile_m3 * marge_volume_ratio


def orientations_possibles(bloc: Bloc) -> tuple[tuple[float, float, float], ...]:
    """Renvoie les orientations (longueur, largeur, hauteur) physiquement valides pour ce bloc.

    Si `orientation_autorisee` est faux, seule l'orientation d'origine est renvoyée (le bloc
    ne doit pas être pivoté). Sinon, les 6 permutations des 3 dimensions sont renvoyées
    (avec doublons si certaines dimensions sont égales entre elles).
    """
    dims = (bloc.longueur_cm, bloc.largeur_cm, bloc.hauteur_cm)
    if not bloc.orientation_autorisee:
        return (dims,)
    return tuple((dims[i], dims[j], dims[k]) for i, j, k in permutations(range(3)))


def tient_en_dimensions(
    bloc: Bloc, camion: Camion, marge_cm: float = MARGE_SECURITE_CM_DEFAUT
) -> bool:
    """Le bloc peut-il physiquement tenir dans l'espace intérieur du camion ?

    Si le bloc est orientable (`orientation_autorisee`), toute permutation de
    ses trois dimensions est testée. Sinon, ses dimensions doivent tenir telles
    quelles, axe par axe (longueur/largeur/hauteur), sans pivoter. La comparaison se fait
    contre les dimensions utiles du camion, marge de sécurité déduite (voir
    `dimensions_utiles`).
    """
    dims_camion = dimensions_utiles(camion, marge_cm)

    return any(
        all(d <= c for d, c in zip(orientation, dims_camion, strict=True))
        for orientation in orientations_possibles(bloc)
    )


def tient_en_volume(
    bloc: Bloc, camion: Camion, marge_volume_ratio: float = MARGE_SECURITE_VOLUME_RATIO_DEFAUT
) -> bool:
    """Le volume du bloc tient-il dans le volume utile du camion (marge de sécurité déduite) ?"""
    assert bloc.volume_m3 is not None
    return bloc.volume_m3 <= volume_utile_avec_marge(camion, marge_volume_ratio)


def tient_en_poids(bloc: Bloc, camion: Camion) -> bool:
    """Le poids du bloc respecte-t-il le poids maximum autorisé du camion ?

    Aucune marge de sécurité appliquée ici : la marge introduite par `MARGE_SECURITE_CM_DEFAUT`
    et `MARGE_SECURITE_VOLUME_RATIO_DEFAUT` couvre l'incertitude sur les tailles, pas sur le
    poids (voir docs/optimization.md — le poids max reste une limite réglementaire/sécurité
    à respecter strictement, sans marge de confort).
    """
    return bloc.poids_kg <= camion.poids_max_kg


def tient_dans_camion(
    bloc: Bloc,
    camion: Camion,
    marge_cm: float = MARGE_SECURITE_CM_DEFAUT,
    marge_volume_ratio: float = MARGE_SECURITE_VOLUME_RATIO_DEFAUT,
) -> bool:
    """Un bloc pris isolément respecte-t-il toutes les contraintes dures de base ?

    Ne vérifie que dimensions/volume/poids (voir [docs/optimization.md](../docs/optimization.md)
    pour la liste complète des contraintes dures, dont certaines — portes, essieux —
    seront traitées en phase 3/7).
    """
    return (
        tient_en_dimensions(bloc, camion, marge_cm)
        and tient_en_volume(bloc, camion, marge_volume_ratio)
        and tient_en_poids(bloc, camion)
    )
