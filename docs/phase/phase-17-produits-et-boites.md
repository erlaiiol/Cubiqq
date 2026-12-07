# Phase 17 — Produits, boîtes et composition des blocs

**Statut : terminé**

## Objectif

Aujourd'hui un [Bloc](../phase/phase-1-modele-donnees.md) n'a que des dimensions/poids saisis à la main, sans lien avec ce qu'il contient réellement. Un responsable logistique qui charge le même type de contenu régulièrement (ex. "24x assiettes fête", "66x verres romain") doit re-mesurer chaque bloc à chaque fois, alors que la taille/le poids pourraient être déduits d'un catalogue réutilisable.

Le but de cette phase : permettre de décrire un `Bloc` comme une composition de `Produit`s (avec quantités), et laisser le logiciel **deviner** la taille/le poids du bloc à partir de ce catalogue et des `Boite`s de conditionnement déclarées — sans jamais imposer cette estimation, les dimensions du bloc restent toujours éditables à la main.

Les fiches PDF logistiques (page trajet + page quantités par client à faire signer) sont explicitement hors scope de cette phase (voir [phase 19](phase-19-fiches-pdf-logistiques.md), qui en dépend).

## Décisions actées avec l'utilisateur avant codage

1. **`Produit` a toujours une taille/poids unitaire** (ex. 1 verre), le conditionnement (boîte) est une notion séparée — pas de produit dont la taille n'existe qu'au niveau de sa boîte.
2. **`Boite` est une entité à part entière**, avec son propre stock possédé, et une **capacité déclarée sur la boîte** ("cette boîte contient jusqu'à N unités de tel produit") plutôt que sur le produit — une même boîte peut déclarer des capacités pour plusieurs produits différents.
3. **Estimation de taille du bloc = heuristique simple**, pas de réutilisation du solveur CP-SAT de `engine/placement.py` (hors scope "pas de sur-architecture" — voir `development-rules.md`).
4. **Front : un onglet "Produits"** avec deux sous-sections (Produits / Boîtes), catalogue CRUD séparé — la composition d'un bloc (choix produit + quantité) se fait dans le formulaire Bloc existant, pas dans ce nouvel onglet.
5. **Dépassement de stock de boîtes (tous blocs actifs confondus) = avertissement non bloquant**, cohérent avec la philosophie déjà en place pour les estimations/inventaires déclaratifs (voir `AvertissementPlacement`, [phase 9](phase-9-optimisations-avancees.md)/[phase 11](phase-11-rejeu-trajet.md)) : jamais de contrainte dure.

## Périmètre technique

- `api/models.py` : `ProduitORM` (`produits`), `BoiteORM` (`boites`), `BoiteProduitORM` (`boite_produits`, capacité), et `BlocORM.composition` (JSONB, liste `{produit_id, quantite}`).
- Migration Alembic dédiée (nouvelles tables + colonne JSONB sur `blocs` avec `server_default`, même piège que l'ajout d'`essieux` sur `camions` en phase 9).
- `engine/composition.py` (nouveau module pur, sans dépendance FastAPI/DB) : `allouer_et_estimer` — choix des boîtes par produit, calcul poids/volume/empreinte du bloc résultant.
- `api/composition.py` : helper de chargement du catalogue et de calcul du stock de boîtes déjà utilisé par les blocs actifs (même rôle que `api/mission_taches.py`).
- Nouveaux routeurs `api/routers/produits.py`, `api/routers/boites.py` (CRUD + corbeille, calqués sur `api/routers/blocs.py`), et `POST /blocs/estimer-composition` ajouté à `api/routers/blocs.py`.
- Flutter : nouvel onglet "Produits" (`produits_screen.dart`, sous-sections Produits/Boîtes), `produit_form_screen.dart`, `boite_form_screen.dart`, section "Composition" + bouton "Estimer la taille" dans `bloc_form_screen.dart`.

## Tâches

- [x] Migration + modèles `ProduitORM`/`BoiteORM`/`BoiteProduitORM` + `BlocORM.composition`.
- [x] `engine/composition.py` (`allouer_et_estimer`) + tests.
- [x] `api/composition.py` (catalogue + stock de boîtes utilisé).
- [x] `api/routers/produits.py`, `api/routers/boites.py`, `POST /blocs/estimer-composition`.
- [x] Schémas Pydantic associés (`ProduitEcriture/Lecture`, `BoiteEcriture/Lecture`, `CapaciteBoite`, `LigneCompositionBloc`, `EstimationCompositionEntree/Sortie`).
- [x] Tests backend (`test_produits.py`, `test_boites.py`, `test_composition.py`), `mypy --strict`, `ruff check`.
- [x] Modèles/provider/repository Flutter (`Produit`, `Boite`, `ProduitsProvider`, `BoitesProvider`).
- [x] Écrans `produits_screen.dart`, `produit_form_screen.dart`, `boite_form_screen.dart`, onglet dans `home_shell.dart`.
- [x] Section "Composition" + bouton "Estimer la taille" dans `bloc_form_screen.dart`.
- [x] Tests Flutter, `flutter analyze`, `flutter test`, `flutter build web`.

## Critères de validation (Definition of Done)

- Un responsable logistique peut créer des produits et des boîtes (avec capacités par produit), composer un bloc à partir de produits/quantités, et obtenir une estimation de taille/poids pré-remplie mais toujours modifiable manuellement.
- Un dépassement du stock de boîtes déclaré ne bloque jamais la sauvegarde d'un bloc — un avertissement informatif suffit.
- Aucune régression sur les phases 1 à 16 (suite de tests complète, `mypy --strict`, `ruff check`, `flutter analyze`/`flutter test`).

## Notes de complétion

### Backend

- **Schéma** : `ProduitORM`/`BoiteORM` suivent le squelette corbeille de `BlocORM` ; `BoiteProduitORM`
  (capacité) utilise une PK composite (`boite_id`, `produit_id`) comme `mission_employes`/
  `tache_blocs`, sans surrogate key. `BlocORM.composition` est un JSONB `list[{"produit_id": str,
  "quantite": int}]` — même précédent que `CamionORM.essieux`/`CalculORM.camion_ids` : jamais
  interrogé champ par champ en SQL.
- **Piège Numeric → Decimal rencontré et corrigé** : `engine.composition.allouer_et_estimer` fait
  de l'arithmétique `float` pure ; les colonnes `Numeric` de SQLAlchemy reviennent en
  `decimal.Decimal` via psycopg, ce qui casse `+=` entre `float` et `Decimal`. Corrigé en
  convertissant explicitement en `float()` à la frontière ORM→domaine dans
  `api/composition.py::charger_catalogue`, même précédent que `api/engine_adapters.py`
  (`camion_orm_vers_domaine`/`bloc_orm_vers_domaine`) — aucun nouveau pattern introduit.
- **Piège de variance mypy rencontré et corrigé** : `CapaciteBoiteLecture(CapaciteBoiteEcriture)`
  avec `BoiteLecture.capacites: list[CapaciteBoiteLecture]` (redéclaré plus étroit que
  `BoiteEcriture.capacites: list[CapaciteBoiteEcriture]`) viole l'invariance des listes en mode
  strict. Corrigé en fusionnant les deux en une seule classe `CapaciteBoite` (`from_attributes=True`),
  même précédent que `Essieu` — la différence avec `Essieu` est que `BoiteORM.capacites` est une
  vraie relation ORM (objets `BoiteProduitORM`), pas des dicts JSONB, d'où le besoin réel de
  `from_attributes=True` ici.
- **Décision d'algorithme** : l'allocation de boîtes (`allouer_et_estimer`) est **indépendante du
  stock** — elle choisit toujours la boîte à plus grande capacité pour un produit donné, sans
  connaître le stock déjà utilisé par d'autres blocs. Le contrôle de stock est un agrégat
  inter-blocs séparé (`api/composition.py::stock_utilise_par_boite`, ré-invoque
  `allouer_et_estimer` sur la composition déjà stockée de chaque bloc actif), ce qui évite toute
  dépendance circulaire entre "quelle boîte choisir" et "combien en reste-t-il ailleurs".
- **Vérifié réellement** : migration testée `upgrade`/`downgrade`/`upgrade` sur la base de
  développement réelle (`docker-compose`, Postgres 16) ; 32 nouveaux tests + suite complète
  (334 tests) verts, `mypy --strict`/`ruff check` sans erreur sur `api/`/`engine/`.

### App Flutter

- Nouvel onglet "Produits" dans `home_shell.dart` (6ᵉ position), écran à sélecteur interne
  (`SegmentedButton`) plutôt que deux onglets séparés — conforme à la décision actée.
- `bloc_form_screen.dart` : section "Composition" + bouton "Estimer la taille" à côté du bouton
  caméra existant, même idiome (`SnackBar` informatif, jamais bloquant, champs pré-remplis mais
  toujours éditables).
- **Piège de type rencontré et corrigé** : un helper de test partagé typé
  `List<ChangeNotifierProvider>` (type brut, sans paramètre générique) force `T=dynamic` pour
  chaque `ChangeNotifierProvider(create: ...)` de la liste par inférence descendante — les
  providers obtenus ne correspondent alors plus au type recherché par `context.watch<T>()`
  (`ProviderNotFoundException` au runtime, aucune erreur à la compilation). Corrigé en typant le
  helper `List<SingleChildWidget>` (le type réel attendu par `MultiProvider.providers`) et en
  paramétrant explicitement chaque `ChangeNotifierProvider<T>`.
- **Vérifié réellement** : `flutter analyze` (0 issue), `flutter test` (26/27 verts — le seul échec,
  `journees_screen_test.dart`, est un test préexistant sensible à la date système, sans rapport
  avec cette phase), `flutter build web` (compilation réelle réussie).

## Note ajoutée le 2026-09-17 — vocabulaire "Produit/Ressource"

Clarification conceptuelle actée avec l'utilisateur, **sans changement de code** :
`Produit` est la ressource de base du système — les informations originelles (poids, prix)
qu'il porte sont transmises puis réajustables au fil des conditionnements (`Boite`, dont un
type déclare des `capacites` par produit — voir `BoiteProduitORM` ci-dessus — puis `Bloc`,
dont `poids_kg`/dimensions sont une estimation initiale depuis la composition, stockée et
toujours éditable, jamais recalculée en direct). Cette hiérarchie Produit → Boîte → Bloc
existe déjà dans le code tel quel ; le terme "Ressource" est un vocabulaire à réutiliser
dans la documentation produit (cohérent avec `Camion`/`Employe` déjà qualifiés de
"ressources" en [phase 31](phase-31-aptitude-disponibilite-ressources.md)), pas une entité
ou un renommage à coder. À reporter dans `docs/product.md` lors de sa mise à jour
([phase 38](phase-38-durcissement-multi-tenant-doc.md)).
