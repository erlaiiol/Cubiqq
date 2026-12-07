"""Estimation de la taille/du poids d'un `Bloc` à partir des produits qui le composent (voir
[phase 17](../docs/phase/phase-17-produits-et-boites.md)).

Module pur, sans dépendance à FastAPI/PostgreSQL — même découplage que `engine/placement.py`
(voir [architecture.md](../docs/architecture.md)). Ne modélise volontairement pas un vrai
bin-packing des boîtes dans le bloc (contrairement à `engine/placement.py` pour les blocs dans un
camion) : une heuristique simple suffit ici, la taille/le poids qui en résulte n'est jamais
qu'une estimation pré-remplie, toujours modifiable à la main côté formulaire (voir
development-rules.md, "pas de sur-architecture").

Unités : dimensions en cm, poids en kg, volume en m3 (mêmes conventions que `engine/models.py`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ProduitCompose:
    """Un produit du catalogue, tel que nécessaire à l'estimation — pas le modèle de
    persistance complet (voir `api.models.ProduitORM`)."""

    id: str
    poids_kg: float
    longueur_cm: float
    largeur_cm: float
    hauteur_cm: float

    @property
    def volume_m3(self) -> float:
        return (self.longueur_cm * self.largeur_cm * self.hauteur_cm) / 1_000_000


@dataclass(frozen=True)
class BoiteCompose:
    """Une boîte de conditionnement du catalogue, avec ses capacités par produit (voir
    `api.models.BoiteORM`/`BoiteProduitORM`). `capacites` associe un id de produit au nombre
    maximal d'unités de ce produit que la boîte peut contenir."""

    id: str
    poids_kg: float
    longueur_cm: float
    largeur_cm: float
    hauteur_cm: float
    stock_total: int
    capacites: dict[str, int]

    @property
    def volume_m3(self) -> float:
        return (self.longueur_cm * self.largeur_cm * self.hauteur_cm) / 1_000_000


@dataclass(frozen=True)
class LigneComposition:
    """Une ligne de la composition demandée pour un bloc : `quantite` unités de `produit_id`."""

    produit_id: str
    quantite: int


@dataclass(frozen=True)
class AllocationBoite:
    """Le nombre de boîtes d'un type donné retenues pour couvrir la quantité demandée d'un
    produit — informatif (affichable comme "prendre N boîtes de tel type"), pas une contrainte."""

    boite_id: str
    produit_id: str
    nombre_boites: int


@dataclass(frozen=True)
class ResultatAllocation:
    """Résultat de `allouer_et_estimer` : l'allocation de boîtes retenue et l'estimation de
    taille/poids du bloc qui en résulte."""

    allocations: tuple[AllocationBoite, ...]
    longueur_cm: float
    largeur_cm: float
    hauteur_cm: float
    poids_kg: float


def allouer_et_estimer(
    lignes: list[LigneComposition],
    produits: dict[str, ProduitCompose],
    boites: list[BoiteCompose],
) -> ResultatAllocation:
    """Calcule l'allocation de boîtes et l'estimation de taille/poids d'un bloc composé des
    `lignes` données.

    Algorithme volontairement simple (voir docstring du module) :

    1. Pour chaque ligne, parmi les boîtes déclarant une capacité pour ce produit, retient celle
       à la plus grande capacité (minimise le nombre de boîtes nécessaires) — ignore le stock
       disponible à ce stade : le stock est une préoccupation d'agrégation inter-blocs, hors de
       ce module pur (voir `api/composition.py`), pas un critère de choix de boîte. Si aucune
       boîte ne déclare de capacité pour ce produit, la quantité reste "en vrac" : ses
       dimensions/poids unitaires contribuent directement à l'estimation plutôt que d'être
       ignorée ou de faire échouer le calcul (fail loud aurait été excessif ici : l'absence de
       conditionnement déclaré est un cas normal, pas une erreur).
    2. Poids total = somme du poids du contenu (quantité × poids unitaire du produit, qu'il soit
       en boîte ou en vrac) + somme du poids à vide de chaque boîte utilisée — la boîte elle-même
       a un poids propre qui s'ajoute à son contenu.
    3. Volume total = somme du volume externe des boîtes utilisées + somme du volume unitaire des
       produits restés en vrac (le volume d'un produit mis en boîte est déjà capturé par le
       volume de sa boîte, pas compté une deuxième fois).
    4. Empreinte au sol (longueur/largeur) = le maximum de chaque dimension parmi tous les
       éléments utilisés (boîtes et produits en vrac) : le bloc ne peut physiquement pas être
       plus petit que son plus grand élément. La hauteur empile le volume restant sur cette
       empreinte (`volume_total / (longueur × largeur)`), avec un plancher à la hauteur du plus
       haut élément — modélise "les éléments sont posés sur/à côté du plus grand, jamais que
       le tout tienne dans un volume plus petit que son composant le plus encombrant". C'est un
       choix de modélisation assumé, pas une simulation géométrique réelle (contrairement au
       placement 3D exact dans un camion, voir `engine/placement.py`) : suffisant pour
       pré-remplir un formulaire que l'utilisateur reste toujours libre de corriger.
    """
    allocations: list[AllocationBoite] = []
    poids_total = 0.0
    volume_total = 0.0
    longueur_max = 0.0
    largeur_max = 0.0
    hauteur_max = 0.0

    for ligne in lignes:
        produit = produits[ligne.produit_id]
        poids_total += ligne.quantite * produit.poids_kg

        boite = _meilleure_boite(ligne.produit_id, boites)
        if boite is None:
            volume_total += ligne.quantite * produit.volume_m3
            longueur_max = max(longueur_max, produit.longueur_cm)
            largeur_max = max(largeur_max, produit.largeur_cm)
            hauteur_max = max(hauteur_max, produit.hauteur_cm)
            continue

        capacite = boite.capacites[ligne.produit_id]
        nombre_boites = math.ceil(ligne.quantite / capacite)
        allocations.append(
            AllocationBoite(
                boite_id=boite.id, produit_id=ligne.produit_id, nombre_boites=nombre_boites
            )
        )
        poids_total += nombre_boites * boite.poids_kg
        volume_total += nombre_boites * boite.volume_m3
        longueur_max = max(longueur_max, boite.longueur_cm)
        largeur_max = max(largeur_max, boite.largeur_cm)
        hauteur_max = max(hauteur_max, boite.hauteur_cm)

    empreinte = longueur_max * largeur_max
    hauteur_empilee = volume_total * 1_000_000 / empreinte if empreinte > 0 else 0.0
    hauteur_cm = max(hauteur_max, hauteur_empilee)

    return ResultatAllocation(
        allocations=tuple(allocations),
        longueur_cm=longueur_max,
        largeur_cm=largeur_max,
        hauteur_cm=hauteur_cm,
        poids_kg=poids_total,
    )


def _meilleure_boite(produit_id: str, boites: list[BoiteCompose]) -> BoiteCompose | None:
    candidates = [b for b in boites if produit_id in b.capacites]
    if not candidates:
        return None
    return max(candidates, key=lambda b: b.capacites[produit_id])
