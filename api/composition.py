"""Pont entre la persistance (`api.models`) et le moteur pur d'estimation de composition
(`engine.composition`) — même rôle que `api/mission_taches.py` pour les tâches/missions : évite
de dupliquer le chargement du catalogue à chaque appelant (voir
[phase 17](../docs/phase/phase-17-produits-et-boites.md)).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models import BlocORM, BoiteORM, ProduitORM
from engine.composition import BoiteCompose, LigneComposition, ProduitCompose, allouer_et_estimer


def charger_catalogue(
    db: Session, entreprise_id: uuid.UUID
) -> tuple[dict[str, ProduitCompose], list[BoiteCompose]]:
    """Charge les produits et boîtes actifs (hors corbeille) de l'entreprise courante (voir
    [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md)) sous la forme attendue par
    `engine.composition.allouer_et_estimer`."""
    produits_orm = db.scalars(
        select(ProduitORM).where(
            ProduitORM.entreprise_id == entreprise_id, ProduitORM.supprime_le.is_(None)
        )
    ).all()
    # `Numeric` revient en `decimal.Decimal` via SQLAlchemy/psycopg — converti explicitement en
    # `float` à la frontière du domaine, même précédent que `api/engine_adapters.py`
    # (`camion_orm_vers_domaine`/`bloc_orm_vers_domaine`).
    produits = {
        str(p.id): ProduitCompose(
            id=str(p.id),
            poids_kg=float(p.poids_unitaire_kg),
            longueur_cm=float(p.longueur_cm),
            largeur_cm=float(p.largeur_cm),
            hauteur_cm=float(p.hauteur_cm),
        )
        for p in produits_orm
    }

    boites_orm = db.scalars(
        select(BoiteORM).where(
            BoiteORM.entreprise_id == entreprise_id, BoiteORM.supprime_le.is_(None)
        )
    ).all()
    boites = [
        BoiteCompose(
            id=str(b.id),
            poids_kg=float(b.poids_kg),
            longueur_cm=float(b.longueur_cm),
            largeur_cm=float(b.largeur_cm),
            hauteur_cm=float(b.hauteur_cm),
            stock_total=b.stock_total,
            capacites={str(c.produit_id): c.quantite_max for c in b.capacites},
        )
        for b in boites_orm
    ]
    return produits, boites


def lignes_depuis_composition(composition: list[dict[str, object]]) -> list[LigneComposition]:
    """`composition` n'est jamais écrite que par nos propres routeurs (voir
    `api/routers/blocs.py`), toujours sous la forme `{"produit_id": str, "quantite": int}` — les
    `assert` ci-dessous ne font que le confirmer à mypy, ce n'est pas une validation d'entrée
    externe (déjà faite par `LigneCompositionBloc` côté Pydantic à l'écriture).
    """
    lignes: list[LigneComposition] = []
    for ligne in composition:
        produit_id = ligne["produit_id"]
        quantite = ligne["quantite"]
        assert isinstance(produit_id, str)
        assert isinstance(quantite, int)
        lignes.append(LigneComposition(produit_id=produit_id, quantite=quantite))
    return lignes


def stock_utilise_par_boite(
    db: Session,
    entreprise_id: uuid.UUID,
    produits: dict[str, ProduitCompose],
    boites: list[BoiteCompose],
    bloc_id_exclu: uuid.UUID | None,
) -> dict[str, int]:
    """Additionne, pour chaque type de boîte, le nombre de boîtes déjà utilisées par les blocs
    actifs de l'entreprise courante (hors corbeille, hors `bloc_id_exclu` — le bloc en cours
    d'édition, pour ne pas se compter soi-même en double) ayant une composition non vide.
    Ré-invoque `allouer_et_estimer` sur la composition déjà enregistrée de chacun plutôt que de
    persister une allocation à part (voir
    [phase 17](../docs/phase/phase-17-produits-et-boites.md)) : l'allocation ne dépend que de la
    composition et du catalogue, jamais du stock, donc toujours reproductible sans risque
    d'incohérence avec une valeur mise en cache.
    """
    blocs_actifs = db.scalars(
        select(BlocORM).where(
            BlocORM.entreprise_id == entreprise_id, BlocORM.supprime_le.is_(None)
        )
    ).all()

    stock_utilise: dict[str, int] = {}
    for bloc in blocs_actifs:
        if bloc_id_exclu is not None and bloc.id == bloc_id_exclu:
            continue
        if not bloc.composition:
            continue
        # Ignore les lignes dont le produit a été mis à la corbeille depuis l'enregistrement de
        # ce bloc — un agrégat de stock informatif ne doit pas planter pour tous les autres blocs
        # à cause d'une référence obsolète sur l'un d'entre eux (voir `charger_catalogue`, qui
        # n'inclut que les produits actifs).
        lignes = [
            ligne
            for ligne in lignes_depuis_composition(bloc.composition)
            if ligne.produit_id in produits
        ]
        if not lignes:
            continue
        resultat = allouer_et_estimer(lignes, produits, boites)
        for allocation in resultat.allocations:
            stock_utilise[allocation.boite_id] = (
                stock_utilise.get(allocation.boite_id, 0) + allocation.nombre_boites
            )
    return stock_utilise
