from __future__ import annotations

import pytest

from engine.composition import (
    AllocationBoite,
    BoiteCompose,
    LigneComposition,
    ProduitCompose,
    allouer_et_estimer,
)


def _produit(**overrides: object) -> ProduitCompose:
    valeurs: dict[str, object] = {
        "id": "verre",
        "poids_kg": 0.2,
        "longueur_cm": 8.0,
        "largeur_cm": 8.0,
        "hauteur_cm": 12.0,
    }
    valeurs.update(overrides)
    return ProduitCompose(**valeurs)  # type: ignore[arg-type]


def _boite(**overrides: object) -> BoiteCompose:
    valeurs: dict[str, object] = {
        "id": "boite-12-verres",
        "poids_kg": 1.0,
        "longueur_cm": 40.0,
        "largeur_cm": 30.0,
        "hauteur_cm": 25.0,
        "stock_total": 10,
        "capacites": {"verre": 12},
    }
    valeurs.update(overrides)
    return BoiteCompose(**valeurs)  # type: ignore[arg-type]


def test_quantite_multiple_exacte_de_la_capacite() -> None:
    produits = {"verre": _produit()}
    boites = [_boite()]
    resultat = allouer_et_estimer(
        [LigneComposition(produit_id="verre", quantite=36)], produits, boites
    )
    assert resultat.allocations == (
        AllocationBoite(boite_id="boite-12-verres", produit_id="verre", nombre_boites=3),
    )


def test_quantite_avec_reste_arrondit_au_superieur() -> None:
    produits = {"verre": _produit()}
    boites = [_boite()]
    resultat = allouer_et_estimer(
        [LigneComposition(produit_id="verre", quantite=40)], produits, boites
    )
    assert resultat.allocations == (
        AllocationBoite(boite_id="boite-12-verres", produit_id="verre", nombre_boites=4),
    )


def test_poids_cumule_contenu_et_boites() -> None:
    produits = {"verre": _produit(poids_kg=0.2)}
    boites = [_boite(poids_kg=1.0)]
    resultat = allouer_et_estimer(
        [LigneComposition(produit_id="verre", quantite=36)], produits, boites
    )
    # 36 verres à 0.2 kg + 3 boîtes à 1 kg à vide.
    assert resultat.poids_kg == pytest.approx(36 * 0.2 + 3 * 1.0)


def test_produit_sans_boite_compatible_reste_en_vrac() -> None:
    produits = {"assiette": _produit(id="assiette", poids_kg=0.5, longueur_cm=25.0)}
    boites: list[BoiteCompose] = []
    resultat = allouer_et_estimer(
        [LigneComposition(produit_id="assiette", quantite=24)], produits, boites
    )
    assert resultat.allocations == ()
    assert resultat.poids_kg == pytest.approx(24 * 0.5)
    assert resultat.longueur_cm == pytest.approx(25.0)


def test_plusieurs_produits_heterogenes_dans_le_meme_bloc() -> None:
    produits = {
        "verre": _produit(),
        "assiette": _produit(
            id="assiette", poids_kg=0.5, longueur_cm=25.0, largeur_cm=25.0, hauteur_cm=2.0
        ),
    }
    boites = [_boite()]
    resultat = allouer_et_estimer(
        [
            LigneComposition(produit_id="verre", quantite=36),
            LigneComposition(produit_id="assiette", quantite=24),
        ],
        produits,
        boites,
    )
    assert resultat.allocations == (
        AllocationBoite(boite_id="boite-12-verres", produit_id="verre", nombre_boites=3),
    )
    poids_attendu = 36 * 0.2 + 3 * 1.0 + 24 * 0.5
    assert resultat.poids_kg == pytest.approx(poids_attendu)
    # L'empreinte est celle du plus grand élément (l'assiette, 25x25, dépasse la boîte 40x30... en
    # largeur mais pas en longueur) — vérifie juste que chaque dimension prend bien le max
    # observé, pas une moyenne ou une somme.
    assert resultat.longueur_cm == pytest.approx(40.0)
    assert resultat.largeur_cm == pytest.approx(30.0)


def test_boite_a_plus_grande_capacite_est_preferee() -> None:
    produits = {"verre": _produit()}
    boites = [
        _boite(id="petite-boite", capacites={"verre": 6}),
        _boite(id="grande-boite", capacites={"verre": 12}),
    ]
    resultat = allouer_et_estimer(
        [LigneComposition(produit_id="verre", quantite=24)], produits, boites
    )
    assert resultat.allocations == (
        AllocationBoite(boite_id="grande-boite", produit_id="verre", nombre_boites=2),
    )


def test_hauteur_empile_le_volume_restant_sur_lempreinte() -> None:
    produits = {"verre": _produit()}
    boites = [_boite(longueur_cm=40.0, largeur_cm=30.0, hauteur_cm=25.0, poids_kg=0.0)]
    resultat = allouer_et_estimer(
        [LigneComposition(produit_id="verre", quantite=24)], produits, boites
    )
    # 2 boîtes de 40x30x25 -> volume total = 2 * 0.030 m3 = 0.06 m3, empreinte = 40*30 = 1200 cm2
    # -> hauteur = 0.06 * 1_000_000 / 1200 = 50 cm (exactement l'empilement des 2 boîtes debout).
    assert resultat.hauteur_cm == pytest.approx(50.0)
