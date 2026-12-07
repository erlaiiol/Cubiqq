# Phase 13 — Planification automatique d'une mission

**Statut : terminé**

## Objectif

Jusqu'ici, créer une mission ne posait qu'une coquille (nom, journée, employés) — flotte,
blocs, arrêts et tâches devaient ensuite être construits **manuellement**, tâche par tâche
(voir [phase 6](phase-6-missions-trajets.md)). Le but de cette phase : à la création d'une
mission, permettre de sélectionner les blocs à transporter, les camions disponibles et les
arrêts (dans l'ordre de passage), et laisser le logiciel générer automatiquement le
trajet/les arrêts/les tâches — en utilisant le moins de camions possible.

**Décisions actées avec l'utilisateur avant cette phase** :
1. La correspondance bloc → arrêt se fait automatiquement via le champ `Bloc.destination`
   déjà existant, comparé au libellé des arrêts fournis — pas de mapping manuel bloc par bloc.
2. Une seule tournée partagée : tous les camions utilisés visitent la même liste d'arrêts,
   dans le même ordre — pas de découpage en sous-tournées par camion (un vrai problème de
   tournées de véhicules, impossible à résoudre sans données géographiques que l'app ne
   possède pas).
3. L'ordre de passage aux arrêts est saisi par l'utilisateur à la création (même principe que
   le champ `rang` déjà existant sur les arrêts "classiques") — pas de calcul d'ordre optimal.

**"Camions disponibles" == pool candidat, pas un système de réservation** : aucune notion de
conflit d'agenda entre missions n'existe dans le modèle actuel (un camion peut déjà être
référencé par plusieurs tâches de missions différentes sans contrôle) — cette phase ne change
rien à ça.

## Découverte clé

`api/engine_adapters.py::construire_resultat_calcul` (déjà utilisé par `POST /calculs` en mode
ad hoc) fait déjà tout le travail combinatoire nécessaire : `engine/assignment.py::affecter_blocs`
(bin-packing first-fit-decreasing, camions triés par capacité décroissante) minimise déjà le
nombre de camions utilisés par construction, et `engine/placement.py::placer_blocs` calcule le
placement géométrique réel par camion. **Aucun nouvel algorithme n'a été nécessaire** — cette
phase se limite à appeler cette fonction existante puis à matérialiser son résultat sous forme
de Trajet + Arrêts + Tâches, au lieu d'un calcul ad hoc jetable.

## Périmètre technique

- Nouveau module d'orchestration `api/planification_mission.py`.
- Nouvel endpoint `POST /missions/{id}/planifier` (`api/routers/missions.py`), réservé à une
  mission fraîchement créée sans trajet actif.
- Nouveau schéma `PlanificationMissionDemande` (`api/schemas.py`) ; réponse : `CalculLecture`
  existant (aucune nouvelle forme de réponse).
- Formulaire de création de mission (`app/lib/screens/mission_form_screen.dart`) : section
  optionnelle (switch) révélant sélection de blocs/camions/arrêts, visible uniquement en
  création (pas en édition).
- `scripts/seed_demo.py` : une 4ᵉ mission générée via ce nouveau flux.

## Tâches

- [x] `api/planification_mission.py::planifier_mission_automatiquement` : validations (mission
      sans trajet, blocs/camions existants et actifs, arrêts non vides/sans doublon,
      correspondance bloc → arrêt) puis génération trajet/arrêts/tâches + `Calcul` associé.
- [x] `POST /missions/{id}/planifier`.
- [x] Formulaire de création de mission : sélection blocs/camions/arrêts (idiome réutilisé de
      `tache_form_screen.dart`/`camion_form_screen.dart`), soumission chaînée
      (`POST /missions` puis `POST /missions/{id}/planifier`).
- [x] `CubiqqRepository.planifierMission`.
- [x] `scripts/seed_demo.py` mis à jour (4ᵉ mission, 2 nouveaux blocs).
- [x] Tests backend et Flutter.

## Critères de validation (Definition of Done)

- Une mission créée avec blocs/camions/arrêts sélectionnés obtient un trajet, les arrêts dans
  l'ordre fourni, et des tâches (chargement puis dépôts) cohérentes avec l'affectation
  bloc → camion réellement calculée.
- Le nombre de camions utilisés est le résultat de la minimisation existante
  (`affecter_blocs`), jamais tous les candidats fournis par défaut.
- Un bloc dont la destination ne correspond à aucun arrêt fourni, ou une flotte candidate
  insuffisante, bloque la planification (422) sans laisser de trajet/arrêts/tâches partiels en
  base.
- Une mission ayant déjà un trajet ne peut pas être re-planifiée automatiquement (409).
- `make demo` illustre le flux de bout en bout (mission visible, planifiée automatiquement,
  avec son calcul associé visualisable en 2D/3D).
- Aucune régression sur les phases 1 à 12.

## Notes de complétion

### Backend

- `api/planification_mission.py` : toutes les validations s'exécutent avant tout `db.add()` —
  un échec (bloc sans arrêt correspondant, flotte insuffisante, doublons d'arrêts, mission déjà
  planifiée) ne laisse aucun effet de bord, vérifié explicitement par les tests
  (`api/tests/test_planification_mission.py`).
- Rang des tâches généré dans l'ordre chargement (tous les camions) puis dépôts groupés par
  arrêt dans l'ordre fourni — respecte l'hypothèse déjà documentée et exploitée par
  `api/mission_taches.py::etapes_de_la_mission` (tâches d'un même arrêt consécutives en rang).
- **Piège d'import circulaire rencontré et corrigé** : `api/planification_mission.py` réutilise
  `get_mission_active_ou_404` (défini dans `api/routers/missions.py`), et le nouvel endpoint vit
  dans ce même routeur — un import direct en tête de fichier aurait créé un cycle. Résolu par un
  import différé (à l'intérieur de la fonction de l'endpoint), pattern déjà éprouvé pour ce
  genre de dépendance croisée orchestration ↔ routeur.
- **Piège de test rencontré et corrigé** : un premier test visant à forcer "2 camions
  nécessaires" contraignait les dimensions intérieures des camions candidats, en espérant que
  deux blocs ne puissent pas tenir côte à côte — mais `engine/assignment.py::affecter_blocs`
  n'est qu'une vérification grossière poids/volume, **avant** tout placement géométrique fin
  (comportement déjà documenté, pas un bug) : elle a affecté les deux blocs au même camion en
  se basant uniquement sur le volume disponible, provoquant un échec géométrique global plutôt
  qu'un partage sur deux camions. Corrigé en forçant la séparation via la contrainte que
  `affecter_blocs` vérifie réellement (poids maximum par camion), pas la géométrie.
- 13 tests dédiés, 100 % de couverture sur le nouveau module.

### Flutter

- `mission_form_screen.dart` : la section de planification automatique n'apparaît qu'en
  création (`!_modeEdition`) — éditer une mission déjà planifiée n'a pas de sens pour ce flux
  (l'endpoint refuse toute mission ayant déjà un trajet).
- En cas d'échec de la planification après une création de mission réussie, aucune tentative de
  rollback client : le message d'erreur invite à compléter la mission manuellement depuis son
  détail (cohérent avec le reste de l'app, qui n'a pas de transactions inter-requêtes).
- 2 tests dédiés (`mission_form_screen_test.dart`, nouveau fichier) : régression sur la création
  simple (switch éteint, un seul `POST /missions`), et le flux complet avec la planification
  activée (corps JSON exact envoyé à `POST /missions/{id}/planifier`).

### `scripts/seed_demo.py`

- BLOC-009/BLOC-010 (destinations Toulouse/Nantes) ajoutés spécifiquement pour la 4ᵉ mission.
- 3 camions proposés comme candidats (`camion_1`, `camion_2`, `camion_4`), un seul (le plus
  grand) effectivement utilisé — minimisation illustrée concrètement.
- Décompte final : 4 journées, 5 employés, 4 camions, **10 blocs**, **4 missions** (une par
  statut + une planifiée automatiquement), 4 trajets, 5 arrêts, 2 calculs.

### Vérifié réellement

- `uv run ruff check .`, `uv run mypy`, `uv run pytest --cov=engine --cov=api` : 295 tests,
  100 % de couverture, aucune régression sur les phases 1 à 12.
- `flutter analyze` et `flutter test` : 22 tests.
- Migration `upgrade head` + `scripts/seed_demo.py` exécutés réellement sur une base Postgres
  fraîche (`cubiqq_seed_check`) : la mission "Tournée auto Toulouse-Nantes" a bien un trajet,
  2 arrêts (Toulouse rang 0, Nantes rang 1), 3 tâches (chargement CAMION-1, dépôt Toulouse,
  dépôt Nantes) — confirmé par requêtes SQL directes — et un calcul associé
  (`camion_ids: ["<id de CAMION-1>"]`, un seul camion sur les 3 proposés, `statut: SUCCES`).
