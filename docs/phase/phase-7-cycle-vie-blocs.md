# Phase 7 — Cycle de vie des blocs

**Statut : terminé**

## ⚠️ Correction a posteriori (2026-08-25)

Le mécanisme "bloc estimé" décrit dans ce document (champ `Bloc.estime`, endpoint dédié
`POST /missions/{id}/purger-blocs-estimes`, UI de sélection/purge sur `mission_detail_screen.dart`)
a été **entièrement supprimé** — retour explicite de l'utilisateur : ce concept reposait sur un
malentendu, il n'existe pas de sous-catégorie "estimée" de bloc, un bloc est un bloc. Le besoin
réel ("un bloc peut être créé et supprimé en fin de mission, ou pas") était déjà couvert par le
mécanisme de corbeille générique décrit ci-dessous (`supprime_le` + restauration 7 jours), commun
à toutes les ressources depuis la phase 6 — aucun mécanisme dédié n'était nécessaire.

Voir `migrations/versions/329d6d0469ae_suppression_du_champ_estime.py` pour la migration de
suppression. **Le reste de ce document est conservé tel quel comme trace historique** ; tout ce
qui touche au champ `estime`/à la purge dédiée ci-dessous ne reflète plus le code actuel. Le
cycle de vie du statut de bloc (à la maison / en mission / déposé) et son intégration à la
corbeille, eux, restent valides et inchangés.

## Objectif

Représenter explicitement l'état physique d'un bloc au fil d'une mission (à la maison / en mission / déposé), et fournir ~~un mécanisme pour purger les blocs "estimés" (créés par anticipation d'une mission, dimensions approximatives) une fois leur mission clôturée — plutôt qu'ils s'accumulent indéfiniment en base~~ *(voir correction ci-dessus : la corbeille générique suffit, aucun mécanisme dédié n'a été conservé)*.

**Le doc original de cette phase supposait encore l'ancien modèle bloc↔arrêt direct** (avant la découverte du vrai modèle Mission/Trajet/Tâche en [phase 6](phase-6-missions-trajets.md)) — les décisions ci-dessous ont été retranchées avec l'utilisateur avant tout code :

- **Granularité des transitions : uniquement démarrage/clôture de mission**, pas de "tâche réalisée" cochée en temps réel par l'employé. L'affiliation d'un bloc à une mission se retrace via le lien déjà existant `tache_blocs` (bloc → tâche → trajet → mission), sans champ supplémentaire.
- **État final à la clôture dépend du type de tâche** : un bloc référencé par au moins une tâche de **dépôt** devient `depose` (état terminal — livré chez un client, ne "rentre" pas) ; sinon (chargement/récupération seulement) il redevient `a_la_maison`.
- **La purge réutilise le mécanisme de corbeille de la phase 6** (`supprime_le` + restauration 7 jours) plutôt qu'une suppression physique immédiate — `Bloc` rejoint donc la corbeille, et `api/routers/blocs.py` (resté intact en phase 6) est modifié ici.

## Périmètre technique

- `blocs.statut` (enum `a_la_maison`/`en_mission`/`depose`), `blocs.estime` (bool), `blocs.supprime_le` (corbeille).
- Transitions pilotées uniquement par `POST /missions/{id}/demarrer` et `.../cloturer` — jamais par une action bloc par bloc.
- `POST /missions/{id}/purger-blocs-estimes` : purge (mise à la corbeille) de blocs estimés confirmés individuellement, avec double garde-fou serveur (bloc rattaché à cette mission, bloc réellement estimé).
- Helper partagé `api/mission_taches.py` (traversée trajets → tâches, dérivation bloc → types de tâche), réutilisé par la dérivation de calcul, les transitions de mission et la validation de purge.

## Tâches

- [x] Définir la machine à états du statut de bloc (démarrage → `en_mission` pour tout bloc référencé ; clôture → `depose` si référencé par une tâche de dépôt, sinon `a_la_maison`) et l'implémenter dans `api/routers/missions.py`.
- [x] Implémenter le champ `estime` sur `Bloc`, réglable à la création/édition.
- [x] Implémenter le déclenchement de purge (`POST /missions/{id}/purger-blocs-estimes`) : confirmation explicite bloc par bloc, refus serveur si mission non clôturée, bloc hors mission, ou bloc non estimé.
- [x] Documenter le sort des blocs non estimés (réels) à la clôture : `depose` (dépôt) ou `a_la_maison` (sinon) — jamais purgés, quel que soit leur statut.
- [x] Exposer le statut du bloc dans l'app Flutter (badge coloré sur `blocs_screen.dart`, chips sur `mission_detail_screen.dart`).
- [x] Tests d'intégration API (240 tests au total, 100 % de couverture) et tests Flutter (badge de statut, switch "estimé", corbeille/restauration).

## Critères de validation (Definition of Done)

- Aucun bloc réel (non estimé) n'est jamais supprimé par le mécanisme de purge — vérifié par un test dédié (`test_purger_bloc_non_estime_est_refuse`, 422 serveur, pas seulement un filtre UI).
- Toute purge est une action explicite et confirmée par l'utilisateur (sélection bloc par bloc + dialogue de confirmation côté app), jamais un effet de bord automatique de la clôture d'une mission.
- Le statut d'un bloc reflète fidèlement son état physique réel à chaque transition de mission, sans intervention manuelle bloc par bloc — vérifié de bout en bout sur un serveur réel (voir notes ci-dessous).

## Notes de complétion

### Backend

- **`api/mission_taches.py`** (nouveau) : `taches_actives_de_la_mission` et `blocs_par_type_tache_de_la_mission`, partagées par `calculs.py` (dérivation), `missions.py` (transitions + purge) — évite de dupliquer 3 fois la traversée trajets→tâches déjà écrite en phase 6, même justification que `api/corbeille.py`.
- **`Bloc` rejoint la corbeille** : `api/routers/blocs.py`, seul routeur non touché en phase 6, aligné sur le pattern des 6 ressources (`DELETE` → mise à jour `supprime_le` + 200, `POST /{id}/restaurer`, filtre `corbeille` sur la liste). `_recuperer_blocs_ou_404`/`_deriver_depuis_mission` (`calculs.py`) filtrent désormais les blocs à la corbeille — un bloc supprimé ne peut plus entrer dans un nouveau calcul, ni ad hoc ni via une mission.
- **Piège de migration rencontré et corrigé** : ajouter une colonne `NOT NULL` sans `server_default` via `ALTER TABLE` sur une table **préexistante** (`blocs`, contrairement aux tables neuves de la phase 6) échoue dès qu'elle contient une ligne — corrigé en ajoutant `server_default` explicites (`'A_LA_MAISON'`, `false`) alignés sur les défauts applicatifs.
- **Piège de migration rencontré et corrigé (bis)** : `op.add_column` avec un type `sa.Enum(...)` ne crée pas automatiquement le type ENUM Postgres sous-jacent, contrairement à `op.create_table` (qui le fait implicitement) — corrigé en appelant `statut_bloc.create(op.get_bind(), checkfirst=True)` avant `add_column`. Combiné au piège déjà connu (le `downgrade()` doit aussi dropper explicitement le type) : cycle `upgrade`/`downgrade`/`upgrade` vérifié réellement sur une base recréée à neuf.
- **Tests** : 240 tests au total, 100 % de couverture, `mypy --strict`/`ruff check` sans erreur. Scénario de non-régression explicite : un bloc référencé à la fois par une tâche de dépôt et par une tâche de récupération dans la même mission (`_construire_mission_prete_a_demarrer`) valide la répartition `depose`/`a_la_maison` en une seule clôture. Vérifié aussi qu'un bloc mis à la corbeille indépendamment entre le démarrage et la clôture d'une mission ne fait pas échouer la clôture (simplement ignoré).
- **Vérifié réellement sur un serveur `uvicorn`** : cycle complet bloc estimé créé (`a_la_maison`) → mission démarrée (`en_mission`) → mission clôturée (`depose`, référencé par une tâche de dépôt) → purgé via `/missions/{id}/purger-blocs-estimes` → absent de `/blocs`, présent dans `/blocs?corbeille=true`.
- **Script de purge** (`scripts/purger_corbeille.py`) étendu à `Bloc` — vérifié réellement (bloc inséré avec une date de suppression vieille de 10 jours, confirmé purgé après exécution).

### App Flutter

- **`blocs_screen.dart`** aligné sur le pattern corbeille de `journees_screen.dart` (bascule active/corbeille, confirmation avant mise à la corbeille via `confirmerMiseALaCorbeille` déjà partagé) + badge de statut coloré par ligne (gris/à la maison, rose/en mission, bleu/déposé) + badge "Estimé" séparé.
- **`bloc_form_screen.dart`** : un `SwitchListTile` "Bloc estimé" ajouté après "Empilable", même idiome que les autres switches.
- **`mission_detail_screen.dart`** : la section "Flotte et blocs déduits" (ajoutée en fin de phase 6) affiche désormais chaque bloc en chip colorée par statut plutôt qu'une liste texte plate ; nouvelle section "Blocs estimés à purger" visible uniquement si la mission est clôturée et qu'au moins un bloc déduit est estimé — sélection multiple + confirmation dédiée (pas `confirmerMiseALaCorbeille`, pensé pour une seule ressource nommée) + appel à `purgerBlocsEstimes`.
- **Piège de test rencontré et corrigé** : un formulaire dépassant la surface de test par défaut (800×600) ne construit pas ses champs hors écran (`bloc_form_screen_test.dart`) — même piège déjà documenté en phase 5 pour `plan_screen_test.dart`, corrigé en élargissant `tester.view.physicalSize`.
- **Piège de test rencontré et corrigé (bis)** : un `MockClient` qui tente de décoder `request.body` en JSON sans distinguer la méthode/le chemin de la requête casse dès qu'une requête `GET` (corps vide) survient après la requête `POST` ciblée — corrigé en routant explicitement sur `request.method`/`request.url.path`.
- **Vérifié réellement** : `flutter analyze` et `flutter test` sans erreur (11 tests), `flutter build web` (compilation réelle) réussie.
