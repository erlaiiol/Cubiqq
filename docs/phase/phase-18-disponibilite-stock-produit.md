# Phase 18 — Disponibilité datée du stock produit

**Statut : terminé**

## Objectif

La [phase 17](phase-17-produits-et-boites.md) donne à chaque `Produit` un stock total possédé "à la maison", mais ce nombre seul ne dit rien sur la faisabilité d'une livraison future : un responsable logistique doit savoir, au moment de rattacher des blocs à une **tâche de dépôt** d'une mission, si le stock suffira à la date de cette mission, compte tenu des dépôts (sorties) et récupérations (entrées) déjà planifiés sur d'autres missions à leurs propres dates.

## Décisions actées avec l'utilisateur avant codage

6. Le contrôle se fait **au rattachement d'un bloc à une tâche de dépôt** (`api/routers/taches.py`) — pas à la simple composition du bloc en [phase 17](phase-17-produits-et-boites.md), qui n'a pas encore de date associée.
7. Le calcul simule un **solde daté** : les mouvements (dépôt = sortie, récupération = entrée) sont triés par date de journée et appliqués dans l'ordre chronologique — pas une simple somme globale sans ordonnancement, pour détecter un déficit intermédiaire même si le solde final est positif.
8. Une rupture de stock projetée reste un **avertissement non bloquant**, cohérent avec le reste de l'app (essieux, mesures caméra, stock de boîtes en phase 17) — jamais un refus serveur.

## Périmètre technique

- `Produit.stock_total` (posé en phase 17) devient la vérité "à ce jour" : ajusté automatiquement à la clôture d'une mission (`api/routers/missions.py::cloturer`), en réutilisant la traversée de `api/mission_taches.py::blocs_par_type_tache_de_la_mission` déjà en place depuis la [phase 7](phase-7-cycle-vie-blocs.md) (décrément sur dépôt, incrément sur récupération seule, jamais négatif).
- Nouveau module `api/stock_produits.py` : mouvements pendants (missions `PLANIFIEE`/`EN_COURS`) et simulation de solde chronologique jusqu'à une date donnée.
- `api/routers/taches.py` : au rattachement d'un bloc à une tâche de dépôt, calcule et expose `avertissements_stock` (champ calculé, non persisté) sur `TacheLecture`.

## Tâches

- [x] `api/routers/missions.py::cloturer` : ajustement de `Produit.stock_total` (décrément dépôt / incrément récupération, clamp à 0).
- [x] `api/stock_produits.py` (`mouvements_pendants`, `solde_minimum_projete`, `avertissements_rupture_pour_tache`).
- [x] `api/routers/taches.py` : `avertissements_stock` sur `TacheLecture` pour les tâches de dépôt.
- [x] Tests backend (`test_missions.py` étendu, nouveau `test_stock_produits.py`), `mypy --strict`, `ruff check`.
- [x] Flutter : champ "Stock total" sur `produit_form_screen.dart` (posé en phase 17), affichage de `avertissementsStock` (`SnackBar`) dans `tache_form_screen.dart`.
- [x] Tests Flutter associés.

## Critères de validation (Definition of Done)

- Clôturer une mission ajuste correctement `Produit.stock_total` selon les tâches de dépôt/récupération de ses blocs composés.
- Rattacher un bloc à une tâche de dépôt dont la date dépasse le stock disponible projeté déclenche un avertissement visible, sans jamais bloquer l'enregistrement.
- Un déficit intermédiaire entre deux dates est détecté même si le solde final redevient positif (vérifié par un test dédié à trois missions).
- Aucune régression sur les phases 1 à 17.

## Notes de complétion

### Backend

- **Écart assumé par rapport au périmètre initial** : plutôt qu'une fonction
  `avertissements_rupture(db, produit_id, quantite_demandee, a_la_date)` prenant la quantité en
  paramètre explicite, l'implémentation retenue est `avertissements_rupture_pour_tache(db, tache)`
  qui relit l'état déjà commité en base (la tâche vient d'être créée/modifiée avec ses
  `bloc_ids`) et calcule directement `solde_minimum_projete` par produit référencé. Plus simple :
  pas besoin d'injecter un mouvement "virtuel" séparé, l'état réel après commit suffit.
- **Précédence DEPOT > RECUPERATION reprise telle quelle** de `cloturer_mission` (phase 7) dans
  `mouvements_pendants` : un bloc référencé par les deux dans la même mission compte comme un
  dépôt (livré, terminal), jamais un aller-retour neutre — cohérence intentionnelle entre le
  statut du bloc et le mouvement de stock qu'il représente.
- **Simplification assumée et documentée dans le code** : les mouvements sont résolus à la
  journée (`date`), pas à l'heure — l'ordre entre mouvements d'une même date n'est pas garanti,
  seul l'ordre entre journées différentes affecte le résultat. Cohérent avec le modèle
  Mission/Journée existant, qui n'a jamais eu de notion d'heure.
- **Vérifié réellement** : scénario à trois missions (`test_deficit_intermediaire_...`) confirmant
  qu'un déficit entre deux dates est détecté même quand une récupération future ferait revenir le
  solde final au positif — le point central de la phase. Suite complète : 340 tests backend verts,
  `mypy --strict`/`ruff check` sans erreur.

### App Flutter

- **`TachesProvider` gagne `derniereTacheEnregistree`** (le dernier `Tache` renvoyé par le
  serveur à `creer`/`modifier`) plutôt que de changer la signature `Future<String?>` déjà utilisée
  partout ailleurs dans l'app — c'est le seul endroit où le serveur renvoie un champ calculé
  (`avertissementsStock`) qu'une simple relecture de liste (`charger()`) ne reconstruirait pas.
- `tache_form_screen.dart` affiche l'avertissement via `SnackBar` juste avant `Navigator.pop()` —
  fonctionne parce que `ScaffoldMessenger` est résolu au niveau racine de `MaterialApp` et survit
  à la navigation (pattern Flutter standard, déjà vérifié par test).
- **Vérifié réellement** : `flutter analyze` (0 issue), `flutter test` (27/28 verts — le seul
  échec, `journees_screen_test.dart`, est un test préexistant sensible à la date système, sans
  rapport avec cette phase).
