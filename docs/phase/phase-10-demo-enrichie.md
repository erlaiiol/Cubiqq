# Phase 10 — Démo enrichie

**Statut : terminé**

## ⚠️ Correction a posteriori (2026-08-25)

Le mécanisme "bloc estimé"/purge dédiée décrit plus bas (deux blocs marqués `estime: true`, flux
de purge dédié) a été **entièrement supprimé** — voir la correction dans
[phase 7](phase-7-cycle-vie-blocs.md). `scripts/seed_demo.py` a été mis à jour en conséquence : les
deux blocs concernés (`BLOC-006`, `BLOC-007`) sont désormais des blocs `depose` ordinaires, sans
distinction "estimée", supprimables/restaurables via la corbeille générique comme n'importe quel
autre bloc. Les notes ci-dessous décrivant le flux de purge dédié et le décompte associé sont
conservées comme trace historique mais ne reflètent plus le script actuel.

## Objectif

`scripts/seed_demo.py` (posé en [phase 5](phase-5-application-mobile.md)) ne peuple qu'un jeu de données minimal (3 camions, 5 blocs, 1 calcul) et n'a jamais été mis à jour depuis — il ne couvre ni les missions/trajets/tâches ([phase 6](phase-6-missions-trajets.md)) ni le cycle de vie des blocs ([phase 7](phase-7-cycle-vie-blocs.md)). Le but de cette phase est de rendre `make demo` représentatif de l'ensemble du produit : un jeu de données couvrant tous les types d'objets du modèle, en quantité réaliste, et illustrant les interactions clés (rangement 2D/3D, missions à différents statuts, cycle de vie des blocs, assignation employés/camions) pour une démonstration ou un test manuel complet sans avoir à tout créer à la main.

## Périmètre technique

- `scripts/seed_demo.py` réécrit pour peupler Journées, Employés, Camions, Blocs, Missions, Trajets, Arrêts, Tâches et un Calcul, chaque type d'objet en 3 à 10 exemplaires.
- Aucun changement de schéma ni d'API — uniquement des données et le script qui les pose.
- `Makefile` (cibles `demo`/`demo-down`) vérifié et corrigé si l'enrichissement du seed le nécessite.

## Tâches

- [x] Journées (3 à 10), dates relatives à aujourd'hui (passée/aujourd'hui/future) pour rester cohérentes à chaque exécution.
- [x] Employés (3 à 10).
- [x] Camions (3 à 10), gabarits variés.
- [x] Blocs (3 à 10), couvrant les 4 `TypeMobilite`, plusieurs `FixationContenu`, un mélange estimé/non-estimé.
- [x] Missions (3 à 10) : au moins une dans chacun des statuts `planifiee`/`en_cours`/`terminee`.
- [x] Trajets (3 à 10) répartis sur les missions (au moins une mission à plusieurs trajets).
- [x] Arrêts (3 à 10).
- [x] Tâches (3 à 10) couvrant les 4 types (chargement/dépôt/récupération/déchargement), avec des blocs rattachés cohérents.
- [x] Statuts de bloc cohérents avec le statut de la mission qui les référence (à la maison / en mission / déposé), y compris au moins un bloc estimé déposé (candidat à la purge) pour tester ce flux.
- [x] Au moins un calcul avec un résultat exploitable en vue dessus/arrière (SVG) et en 3D interactif.
- [x] Vérification manuelle réelle du script contre une vraie base et un vrai serveur API.

## Critères de validation (Definition of Done)

- `make demo` peuple une base couvrant tous les types d'objets du modèle, chacun en 3 à 10 exemplaires.
- Les trois statuts de mission sont représentés, avec des statuts de bloc cohérents avec les transitions réelles (`api/routers/missions.py::demarrer_mission`/`cloturer_mission`).
- Le plan de chargement généré est visualisable dans l'app (vues 2D + 3D).
- `make demo-down` nettoie intégralement la base de démo, sans effet sur la base de dev.

## Notes de complétion

### Choix de conception

- **Dates relatives (`date.today()` ± delta)** plutôt qu'absolues : une démo lancée n'importe quand doit rester cohérente (une mission "en cours" doit correspondre à une journée d'aujourd'hui, pas à une date qui devient fausse le lendemain). Une 4e journée, dans le futur et sans mission, sert aussi à montrer un jour vide dans le calendrier.
- **Transitions de mission rejouées via les mêmes fonctions que les endpoints réels**, pas recalculées à la main : `scripts/seed_demo.py` importe directement `api/mission_taches.py::blocs_par_type_tache_de_la_mission` et reproduit le corps exact de `demarrer_mission`/`cloturer_mission` (`api/routers/missions.py`) pour poser les statuts de bloc — élimine tout risque de divergence entre les données de démo et la règle réelle (`depose` si référencé par une tâche de dépôt, `a_la_maison` sinon, `en_mission` pour toute mission démarrée non encore clôturée).
- **Deux blocs estimés déposés** (`BLOC-006`, `BLOC-007`, tous deux référencés par la tâche de dépôt de la mission "Tournée Bordeaux") dans la mission clôturée, pour que l'écran de détail de cette mission propose immédiatement la section "Blocs estimés à purger" sans configuration manuelle supplémentaire.
- **Calcul rattaché à la mission "en cours"** (`mission_id` renseigné) plutôt qu'un calcul ad hoc — la dérivation flotte/blocs/ordre est recalculée dans le script avec le même algorithme que `api/routers/calculs.py::_deriver_depuis_mission` (impossible à appeler directement sans passer par l'API), plutôt qu'un calcul ad hoc.
- Décompte final : 4 journées, 5 employés, 4 camions, 8 blocs, 3 missions (une par statut), 4 trajets (la mission clôturée a 2 trajets aller/retour), 4 arrêts, 10 tâches, 1 calcul — tous dans la fourchette demandée (3 à 10).

### Vérifié réellement

- Migration `upgrade head` exécutée sur une base `cubiqq_demo` fraîchement créée (`docker exec ... psql -c "CREATE DATABASE cubiqq_demo"`), puis `scripts/seed_demo.py` exécuté sans erreur — toutes les contraintes d'intégrité (dont `ck_tache_arret_coherent_avec_type`, `uq_tache_trajet_rang`, `uq_arret_trajet_rang`, `uq_journee_date`) validées.
- Serveur `uvicorn` réel lancé sur le port de démo (8001) ; connexion via `POST /auth/connexion` avec le compte démo ; effectifs vérifiés par requêtes HTTP réelles sur les 8 ressources (4 journées, 5 employés, 4 camions, 8 blocs, 3 missions, 4 trajets, 4 arrêts, 10 tâches, 1 calcul).
- Statuts de bloc vérifiés un par un via `GET /blocs` : `a_la_maison` pour les blocs de la mission planifiée et le bloc jamais déposé de la mission terminée, `en_mission` pour les 3 blocs de la mission en cours (dont un estimé), `depose` pour les 2 blocs estimés de la mission terminée.
- `GET /calculs/{id}` vérifié avec un `resultat` réellement exploitable (positions x/y/z, couleurs par bloc, ordre et séquence de chargement, `faisable: true`) — directement rendable par les vues 2D/3D existantes de l'app.
- Flux de purge vérifié de bout en bout : `POST /missions/{id}/purger-blocs-estimes` sur les 2 blocs estimés déposés de la mission terminée → `supprime_le` renseigné, effectif actif (`GET /blocs`) passé de 8 à 6, les 2 blocs retrouvés via `GET /blocs?corbeille=true`.
- `make demo-down` (reproduit manuellement : arrêt du serveur + `DROP DATABASE cubiqq_demo`) vérifié réellement : base de démo supprimée, base de dev (`cubiqq`) intacte.
- Suite complète : `uv run ruff check .`, `uv run mypy` (config du projet, `files = ["engine", "api", "scripts"]`) et `uv run pytest --cov=engine --cov=api` (240 tests, 100 % de couverture) tous au vert après la réécriture du script — aucune régression. `flutter analyze` et `flutter test` (12 tests) au vert également, sans modification côté Flutter (phase purement backend/script).
- `Makefile` : cibles `demo`/`demo-down` non modifiées — elles invoquent le script sans connaître son contenu, l'enrichissement n'a donc nécessité aucun changement.
