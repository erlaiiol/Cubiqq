"""Modèles de données fondamentaux du domaine : `Bloc` et `Camion`.

Unités utilisées dans tout le module : dimensions en centimètres (cm),
poids en kilogrammes (kg), volume en mètres cubes (m3).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ModeleInvalideError(ValueError):
    """Levée quand un `Bloc` ou un `Camion` est construit avec des données incohérentes."""


class TypeMobilite(Enum):
    """Moyen de manutention d'un bloc.

    Un chariot à 4 roues tournantes est manœuvrable et pivotable sur place ;
    un chariot à 2 roues tournates l'est beaucoup moins ; une palette est déplacée via
    transpalette ; un bloc porté manuellement n'a ni roues ni palette (ex. une pile
    de chaises empilées à la main).
    """

    CHARIOT_4_ROUES = "chariot_4_roues"
    CHARIOT_2_ROUES = "chariot_2_roues"
    PALETTE = "palette"
    PORTE_MANUELLEMENT = "porte_manuellement"


class FixationContenu(Enum):
    """Comment le contenu d'un bloc est maintenu en place pendant le transport."""

    FILME = "filme"
    SANGLE = "sangle"
    STABLE_SANS_FIXATION = "stable_sans_fixation"


def _valider_positif(nom: str, valeur: float) -> None:
    if valeur <= 0:
        raise ModeleInvalideError(f"{nom} doit être strictement positif, reçu {valeur}")


def _valider_id(id_: str) -> None:
    if not id_:
        raise ModeleInvalideError("id ne peut pas être vide")


@dataclass
class Bloc:
    """Une unité de charge à transporter (chariot 4 roues, chariot 2 roues ou palette).

    Dimensions en cm, poids en kg, volume en m3.
    """

    id: str
    type_mobilite: TypeMobilite
    longueur_cm: float
    largeur_cm: float
    hauteur_cm: float
    poids_kg: float
    destination: str
    orientation_autorisee: bool
    empilable: bool
    fixation_contenu: FixationContenu
    charge_max_supportee_kg: float | None = None
    contraintes: tuple[str, ...] = field(default_factory=tuple)
    volume_m3: float | None = None

    def __post_init__(self) -> None:
        _valider_id(self.id)
        _valider_positif("longueur_cm", self.longueur_cm)
        _valider_positif("largeur_cm", self.largeur_cm)
        _valider_positif("hauteur_cm", self.hauteur_cm)

        if self.poids_kg < 0:
            raise ModeleInvalideError(f"poids_kg ne peut pas être négatif, reçu {self.poids_kg}")

        if self.empilable and self.charge_max_supportee_kg is None:
            raise ModeleInvalideError("un bloc empilable doit préciser charge_max_supportee_kg")
        if self.charge_max_supportee_kg is not None and self.charge_max_supportee_kg < 0:
            raise ModeleInvalideError("charge_max_supportee_kg ne peut pas être négative")

        if self.volume_m3 is None:
            self.volume_m3 = (self.longueur_cm * self.largeur_cm * self.hauteur_cm) / 1_000_000
        else:
            _valider_positif("volume_m3", self.volume_m3)


@dataclass(frozen=True)
class Essieu:
    """Position d'un essieu le long de l'axe longitudinal du camion (0 = fond, même repère
    que `PositionBloc.x_cm`) et charge maximale déclarée (kg). Sert uniquement à une
    estimation indicative de la répartition du poids (voir
    [phase 9](../docs/phase/phase-9-optimisations-avancees.md)) — jamais une contrainte
    bloquante : la réalité terrain reste toujours plus souple qu'un modèle théorique
    simplifié, et le placement moteur ne doit jamais imposer une rigidité qui priverait
    l'employé de son autonomie de jugement.
    """

    position_cm: float
    charge_max_kg: float

    def __post_init__(self) -> None:
        _valider_positif("charge_max_kg", self.charge_max_kg)
        if self.position_cm < 0:
            raise ModeleInvalideError(
                f"position_cm ne peut pas être négative, reçu {self.position_cm}"
            )


@dataclass
class Camion:
    """Un camion à charger.

    Dimensions intérieures en cm, poids en kg, volume utile en m3.
    """

    id: str
    longueur_int_cm: float
    largeur_int_cm: float
    hauteur_int_cm: float
    largeur_porte_cm: float
    hauteur_porte_cm: float
    poids_max_kg: float
    contraintes: tuple[str, ...] = field(default_factory=tuple)
    # Notes libres non structurées (jamais lues par le moteur) — à ne pas confondre avec
    # `essieux` ci-dessous, structuré et exploité par `engine.placement` (voir phase 9).
    contraintes_essieux: tuple[str, ...] = field(default_factory=tuple)
    essieux: tuple[Essieu, ...] = field(default_factory=tuple)
    volume_utile_m3: float | None = None

    def __post_init__(self) -> None:
        _valider_id(self.id)
        _valider_positif("longueur_int_cm", self.longueur_int_cm)
        _valider_positif("largeur_int_cm", self.largeur_int_cm)
        _valider_positif("hauteur_int_cm", self.hauteur_int_cm)
        _valider_positif("largeur_porte_cm", self.largeur_porte_cm)
        _valider_positif("hauteur_porte_cm", self.hauteur_porte_cm)
        _valider_positif("poids_max_kg", self.poids_max_kg)

        if self.volume_utile_m3 is None:
            self.volume_utile_m3 = (
                self.longueur_int_cm * self.largeur_int_cm * self.hauteur_int_cm
            ) / 1_000_000
        else:
            _valider_positif("volume_utile_m3", self.volume_utile_m3)

        if self.essieux:
            positions = [e.position_cm for e in self.essieux]
            if any(p > self.longueur_int_cm for p in positions):
                raise ModeleInvalideError(
                    "la position d'un essieu ne peut pas dépasser la longueur intérieure "
                    "du camion"
                )
            if len(set(positions)) != len(positions):
                raise ModeleInvalideError("deux essieux ne peuvent pas être à la même position")
