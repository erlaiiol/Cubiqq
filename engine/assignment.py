"""Moteur d'affectation : détermine quel `Bloc` va dans quel `Camion`.

Vérifie les contraintes dures globales par camion (poids, volume, dimensions),
avant tout placement géométrique fin (voir [phase 3](../docs/phase/phase-3-moteur-placement.md)).
Deux modes d'usage (voir [docs/product.md](../docs/product.md)) :

- `affecter_blocs` : calcule une affectation à partir d'une flotte disponible.
- `verifier_affectation` : vérifie une affectation déjà fournie en entrée
  (le système existant du client s'en charge parfois).

Unités : dimensions en cm, poids en kg, volume en m3 (voir `engine/models.py`).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

from engine.models import Bloc, Camion
from engine.validation import (
    MARGE_SECURITE_CM_DEFAUT,
    MARGE_SECURITE_VOLUME_RATIO_DEFAUT,
    tient_en_dimensions,
    volume_utile_avec_marge,
)


class TypeAlerte(Enum):
    """Catégorie structurée d'une alerte d'affectation (voir docs/product.md)."""

    BLOC_TROP_GRAND = "bloc_trop_grand"
    BLOC_NON_AFFECTE = "bloc_non_affecte"
    BLOC_INCONNU = "bloc_inconnu"
    CAMION_INCONNU = "camion_inconnu"
    CAMION_SURCHARGE_POIDS = "camion_surcharge_poids"
    CAMION_SURCHARGE_VOLUME = "camion_surcharge_volume"


@dataclass(frozen=True)
class Alerte:
    """Une alerte structurée signalant un cas d'infaisabilité."""

    type: TypeAlerte
    message: str
    bloc_id: str | None = None
    camion_id: str | None = None


@dataclass
class ResultatAffectation:
    """Résultat d'un calcul ou d'une vérification d'affectation blocs → camions."""

    affectation: dict[str, str]
    blocs_non_affectes: tuple[str, ...]
    alertes: tuple[Alerte, ...]

    @property
    def faisable(self) -> bool:
        """Vrai si tous les blocs sont affectés et qu'aucune alerte n'a été levée."""
        return not self.blocs_non_affectes and not self.alertes

    @property
    def camions_utilises(self) -> frozenset[str]:
        """Ensemble des camions effectivement utilisés par cette affectation.

        Utile pour répondre à l'objectif "utiliser le moins de camions possible" (voir
        [docs/optimization.md](../docs/optimization.md)) : une livraison qui nécessite
        plusieurs camions doit pouvoir être identifiée explicitement par l'appelant.
        """
        return frozenset(self.affectation.values())


def _volume_bloc(bloc: Bloc) -> float:
    assert bloc.volume_m3 is not None
    return bloc.volume_m3


def affecter_blocs(
    blocs: list[Bloc],
    camions: list[Camion],
    marge_cm: float = MARGE_SECURITE_CM_DEFAUT,
    marge_volume_ratio: float = MARGE_SECURITE_VOLUME_RATIO_DEFAUT,
) -> ResultatAffectation:
    """Calcule une affectation blocs → camions par heuristique first-fit decreasing.

    Trie les blocs par volume décroissant (poids décroissant en cas d'égalité). Les camions
    sont eux aussi essayés par capacité volume décroissante (poids max décroissant en cas
    d'égalité), pas dans l'ordre reçu : cela concentre le chargement sur le moins de camions
    possible plutôt que d'en entamer un nouveau inutilement (voir
    [docs/optimization.md](../docs/optimization.md), "utiliser le moins de camions possible").
    Un bloc qui ne peut être placé dans aucun camion est remonté dans `blocs_non_affectes`
    avec une alerte structurée expliquant pourquoi.

    `marge_cm`/`marge_volume_ratio` : marge de sécurité sur les tailles (voir
    `engine.validation`), appliquée par défaut pour absorber l'écart entre dimensions
    théoriques et réalité terrain.
    """
    camions_tries = sorted(
        camions,
        key=lambda c: (volume_utile_avec_marge(c, marge_volume_ratio), c.poids_max_kg),
        reverse=True,
    )

    poids_restant = {camion.id: camion.poids_max_kg for camion in camions_tries}
    volume_restant = {
        camion.id: volume_utile_avec_marge(camion, marge_volume_ratio) for camion in camions_tries
    }

    blocs_tries = sorted(blocs, key=lambda b: (_volume_bloc(b), b.poids_kg), reverse=True)

    affectation: dict[str, str] = {}
    blocs_non_affectes: list[str] = []
    alertes: list[Alerte] = []

    for bloc in blocs_tries:
        camion_choisi: Camion | None = None
        for camion in camions_tries:
            if (
                tient_en_dimensions(bloc, camion, marge_cm)
                and bloc.poids_kg <= poids_restant[camion.id]
                and _volume_bloc(bloc) <= volume_restant[camion.id]
            ):
                camion_choisi = camion
                break

        if camion_choisi is None:
            blocs_non_affectes.append(bloc.id)
            if any(tient_en_dimensions(bloc, camion, marge_cm) for camion in camions_tries):
                alertes.append(
                    Alerte(
                        type=TypeAlerte.BLOC_NON_AFFECTE,
                        message=(
                            f"Le bloc {bloc.id} tiendrait dimensionnellement dans au moins un "
                            "camion de la flotte, mais aucune capacité poids/volume restante "
                            "n'est suffisante."
                        ),
                        bloc_id=bloc.id,
                    )
                )
            else:
                alertes.append(
                    Alerte(
                        type=TypeAlerte.BLOC_TROP_GRAND,
                        message=(
                            f"Le bloc {bloc.id} ne tient dimensionnellement dans aucun camion "
                            "de la flotte, même vide."
                        ),
                        bloc_id=bloc.id,
                    )
                )
            continue

        affectation[bloc.id] = camion_choisi.id
        poids_restant[camion_choisi.id] -= bloc.poids_kg
        volume_restant[camion_choisi.id] -= _volume_bloc(bloc)

    return ResultatAffectation(
        affectation=affectation,
        blocs_non_affectes=tuple(blocs_non_affectes),
        alertes=tuple(alertes),
    )


def verifier_affectation(
    affectation: Mapping[str, str],
    blocs: list[Bloc],
    camions: list[Camion],
    marge_cm: float = MARGE_SECURITE_CM_DEFAUT,
    marge_volume_ratio: float = MARGE_SECURITE_VOLUME_RATIO_DEFAUT,
) -> ResultatAffectation:
    """Vérifie qu'une affectation blocs → camions fournie en entrée respecte les contraintes dures.

    À utiliser quand l'affectation existe déjà côté client (voir
    [docs/product.md](../docs/product.md)) : ce n'est plus un calcul mais une vérification
    a posteriori des contraintes dures globales (poids, volume par camion, dimensions par
    bloc). Les références à des blocs ou camions inconnus sont remontées comme des alertes
    plutôt que de lever une exception, pour permettre à l'appelant de voir l'ensemble des
    problèmes en une seule passe.

    `marge_cm`/`marge_volume_ratio` : mêmes marges de sécurité que `affecter_blocs` (voir
    `engine.validation`), appliquées ici aussi pour rester cohérent entre calcul et vérification.
    """
    blocs_par_id = {bloc.id: bloc for bloc in blocs}
    camions_par_id = {camion.id: camion for camion in camions}

    alertes: list[Alerte] = []
    blocs_valides_par_camion: dict[str, list[Bloc]] = {camion.id: [] for camion in camions}

    for bloc_id, camion_id in affectation.items():
        bloc = blocs_par_id.get(bloc_id)
        camion = camions_par_id.get(camion_id)

        if bloc is None:
            alertes.append(
                Alerte(
                    type=TypeAlerte.BLOC_INCONNU,
                    message=f"Le bloc {bloc_id} référencé dans l'affectation est inconnu.",
                    bloc_id=bloc_id,
                )
            )
            continue
        if camion is None:
            alertes.append(
                Alerte(
                    type=TypeAlerte.CAMION_INCONNU,
                    message=f"Le camion {camion_id} référencé dans l'affectation est inconnu.",
                    camion_id=camion_id,
                )
            )
            continue

        if not tient_en_dimensions(bloc, camion, marge_cm):
            alertes.append(
                Alerte(
                    type=TypeAlerte.BLOC_TROP_GRAND,
                    message=(
                        f"Le bloc {bloc_id} ne tient pas dimensionnellement dans le camion "
                        f"{camion_id} qui lui est affecté."
                    ),
                    bloc_id=bloc_id,
                    camion_id=camion_id,
                )
            )
            continue

        blocs_valides_par_camion[camion_id].append(bloc)

    for camion in camions:
        blocs_du_camion = blocs_valides_par_camion[camion.id]
        poids_total = sum((bloc.poids_kg for bloc in blocs_du_camion), 0.0)
        volume_total = sum((_volume_bloc(bloc) for bloc in blocs_du_camion), 0.0)

        if poids_total > camion.poids_max_kg:
            alertes.append(
                Alerte(
                    type=TypeAlerte.CAMION_SURCHARGE_POIDS,
                    message=(
                        f"Le camion {camion.id} est en surcharge de poids : {poids_total} kg "
                        f"affectés pour {camion.poids_max_kg} kg maximum."
                    ),
                    camion_id=camion.id,
                )
            )
        capacite_volume = volume_utile_avec_marge(camion, marge_volume_ratio)
        if volume_total > capacite_volume:
            alertes.append(
                Alerte(
                    type=TypeAlerte.CAMION_SURCHARGE_VOLUME,
                    message=(
                        f"Le camion {camion.id} est en surcharge de volume : {volume_total} m3 "
                        f"affectés pour {capacite_volume} m3 maximum."
                    ),
                    camion_id=camion.id,
                )
            )

    blocs_non_affectes = tuple(bloc.id for bloc in blocs if bloc.id not in affectation)

    return ResultatAffectation(
        affectation=dict(affectation),
        blocs_non_affectes=blocs_non_affectes,
        alertes=tuple(alertes),
    )
