# Phase 30 — Historisation des prix (valorisation figée dans le temps)

**Statut : terminée**

*(Note ajoutée après codage, 2026-09-19)* `LigneCompositionBloc` (entrée) reste
`produit_id`/`quantite` uniquement ; une nouvelle classe `LigneCompositionBlocLecture`
(sortie, dans `api/schemas.py`) ajoute `prix_unitaire_eur_au_moment`, capturé côté serveur dans
`api/routers/blocs.py::_composition_vers_jsonb` en résolvant chaque produit référencé (ce qui
sert aussi de validation d'existence/tenant — plus besoin de la dupliquer dans
`_verifier_references_ou_404`). `BlocEcriture.composition`/`BlocLecture.composition` sont
typés `Sequence[...]` plutôt que `list[...]` pour que mypy strict accepte la surcharge de type
de ligne entre les deux (`list` est invariant, `Sequence` covariant). `api/valorisation.py::
valeur_composition` ne fait plus aucune requête DB : elle lit `prix_unitaire_eur_au_moment`
directement sur chaque ligne — son paramètre `db` (et celui de `valeur_bloc`) a été retiré, la
signature de `valeur_taches`/`valeur_mission`/`valeur_trajet` reste inchangée (elles gardent
`db` pour leurs propres requêtes). Migration `05512df2d0fd` (data-only, pas de DDL : la colonne
reste `JSONB`) : backfill des compositions déjà enregistrées avec le prix catalogue actuel de
chaque produit référencé, via `jsonb_agg`/`jsonb_array_elements`/`jsonb_build_object` — testée
upgrade/downgrade/upgrade en conditions réelles (Postgres de dev, 24 blocs existants dont
plusieurs lignes multi-produits). Tests ajoutés dans `api/tests/test_valorisation.py` couvrant
directement les deux critères de la DoD (changer le prix catalogue après coup ne bouge pas la
valeur d'un bloc déjà créé ; un nouveau bloc après changement de prix reflète le nouveau prix).
296 tests backend au vert (294 + ces 2 nouveaux), mypy strict et ruff propres sur les fichiers
touchés.

## Objectif

Vérification faite dans le code (pas une supposition) : `api/valorisation.py::valeur_composition`
lit `ProduitORM.prix_unitaire_eur` **en direct**, au moment du calcul — jamais une valeur
figée à un instant passé. Conséquence concrète : la valeur affichée d'une mission d'il y a
six mois change silencieusement si le prix catalogue d'un produit a changé depuis. Ça ne se
voyait pas en [phase 20](phase-20-prix-produits-boites-valorisation.md)/
[phase 21](phase-21-statistiques-comptables.md) (une valeur "à l'instant présent" suffisait
à leur périmètre), mais ça devient un vrai problème avec l'ambition d'accumulation de
données pour l'optimisation (voir [vision.md](../vision.md)) et avec
[phase 29](phase-29-historique-valeur-client.md) (valeur d'un client calculée sur son
historique) : un historique dont les valeurs passées bougent avec le présent n'est pas un
historique fiable.

Cette phase fige le prix au moment où la composition d'un bloc est enregistrée, et fait lire
la valorisation depuis ce prix figé plutôt que depuis le catalogue courant.

## Décisions actées avec l'utilisateur avant codage

1. **Le prix est figé à l'écriture de la composition du bloc**, pas à un autre moment
   (ex. pas à la clôture de mission) — c'est le moment où l'estimation
   ([phase 17](phase-17-produits-et-boites.md)) capture déjà les dimensions/poids du
   produit, cohérent d'y capturer aussi son prix au même instant.
2. **Pas de table de lignes de vente séparée** : le prix figé est ajouté directement à
   chaque ligne de `Bloc.composition` (déjà une structure JSON par ligne, voir
   `api/composition.py::lignes_depuis_composition`) plutôt qu'une nouvelle table — cohérent
   avec le développement-rules.md ("pas de sur-architecture") : la donnée existante suffit,
   il manque juste un champ par ligne.
3. **`ProduitORM.prix_unitaire_eur` reste la source pour toute nouvelle composition** — ce
   n'est pas ce prix qui change de nature, c'est uniquement sa lecture différée
   (`valorisation.py`) qui doit désormais lire le prix capturé sur la ligne, pas le
   recalculer depuis le catalogue.

## Périmètre technique

- `engine/composition.py::LigneComposition` (ou la structure Pydantic équivalente côté
  `api/schemas.py`) : ajout d'un champ `prix_unitaire_eur_au_moment` (nombre, requis une
  fois la ligne écrite) — capturé automatiquement côté serveur depuis
  `ProduitORM.prix_unitaire_eur` au moment de l'écriture, jamais fourni par le client
  (pour éviter qu'un client falsifie une valeur historique).
- `api/routers/blocs.py` : au moment d'enregistrer/modifier `Bloc.composition`, résoudre et
  injecter le prix courant de chaque produit référencé dans la ligne.
- `api/valorisation.py::valeur_composition` : lit `prix_unitaire_eur_au_moment` depuis
  chaque ligne au lieu de `db.get(ProduitORM, ...).prix_unitaire_eur` — la fonction n'a
  alors plus besoin d'accéder au catalogue du tout pour valoriser une composition déjà
  écrite.
- Migration Alembic : backfill des compositions déjà existantes (données de dev/démo) avec
  le prix catalogue courant au moment de la migration — c'est la meilleure approximation
  disponible rétroactivement, pas une vraie valeur historique (aucune donnée réelle en
  production à ce jour, voir positioning.md).

## Tâches

- [x] Champ `prix_unitaire_eur_au_moment` sur chaque ligne de composition.
- [x] Capture serveur du prix à l'écriture (`api/routers/blocs.py`).
- [x] `api/valorisation.py` : lecture depuis la ligne, plus depuis le catalogue.
- [x] Migration + backfill des compositions existantes.
- [x] Tests : modifier `ProduitORM.prix_unitaire_eur` après la création d'un bloc ne change
      pas la valeur déjà calculée de ce bloc.

## Critères de validation (Definition of Done)

- La valeur d'un bloc/mission/trajet déjà créé reste strictement identique après un
  changement du prix catalogue du produit concerné.
- Un nouveau bloc composé après un changement de prix reflète le nouveau prix.
- Aucune régression sur les statistiques ([phase 21](phase-21-statistiques-comptables.md))
  ni sur la valorisation existante ([phase 20](phase-20-prix-produits-boites-valorisation.md)).
- Aucune régression sur les phases 1 à 29.
