"""Valorisation monétaire d'un bloc/mission/trajet à partir du prix figé sur chaque ligne de
composition (voir [phase 30](../docs/phase/phase-30-historisation-prix.md), qui corrige la
[phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md) : lire le catalogue en
direct faisait bouger silencieusement la valeur d'un bloc déjà créé) — même rôle que
`api/stock_produits.py`/`api/composition.py` : évite de dupliquer le décodage de
`Bloc.composition` à chaque appelant.

Ne reflète que la valeur des produits transportés (`Bloc.composition`) — le prix d'une boîte
(`BoiteORM.prix_unitaire_eur`) est un coût de remplacement du contenant consultable séparément,
jamais additionné ici (décision actée en phase 20 : `Bloc.composition` ne référence pas les
boîtes réellement utilisées, seulement les produits, voir phase 17).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.mission_taches import taches_actives_de_la_mission
from api.models import BlocORM, Tache


def valeur_composition(composition: list[dict[str, object]]) -> float:
    """N'accède plus au catalogue (voir [phase 30](../docs/phase/phase-30-historisation-prix.md))
    : chaque ligne porte déjà son `prix_vente_unitaire_eur_au_moment`, figé à l'écriture par
    `api/routers/blocs.py` — "valeur transportée" reflète toujours ce qui est facturé au
    client (le prix de vente), jamais le prix d'achat (voir
    [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md))."""
    total = 0.0
    for ligne in composition:
        prix = ligne["prix_vente_unitaire_eur_au_moment"]
        quantite = ligne["quantite"]
        assert isinstance(prix, int | float)
        assert isinstance(quantite, int)
        total += float(prix) * quantite
    return total


def valeur_bloc(bloc: BlocORM) -> float:
    return valeur_composition(bloc.composition)


def valeur_taches(db: Session, taches: list[Tache]) -> float:
    """Déduplique les blocs par id — un bloc référencé par plusieurs tâches (ex. chargement puis
    dépôt) ne doit compter qu'une fois dans la valeur totale."""
    blocs_vus: dict[uuid.UUID, BlocORM] = {}
    for tache in taches:
        for bloc in tache.blocs:
            if bloc.supprime_le is None:
                blocs_vus[bloc.id] = bloc
    return sum(valeur_bloc(bloc) for bloc in blocs_vus.values())


def valeur_mission(db: Session, mission_id: uuid.UUID) -> float:
    return valeur_taches(db, taches_actives_de_la_mission(db, mission_id))


def valeur_trajet(db: Session, trajet_id: uuid.UUID) -> float:
    taches = list(
        db.scalars(
            select(Tache).where(Tache.trajet_id == trajet_id, Tache.supprime_le.is_(None))
        )
    )
    return valeur_taches(db, taches)
