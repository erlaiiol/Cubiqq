# Phase 31 — Aptitude et disponibilité des ressources (camions, employés)

**Statut : terminée**

*(Note ajoutée après codage, 2026-09-19)* Backend et Flutter codés et testés (voir "Notes de
complétion" en fin de document) — la seule interprétation ajoutée en cours de codage, faute
d'un champ "habilitation requise par tâche" dans le périmètre technique ci-dessous : une
habilitation expirée produit un avertissement dès qu'elle est expirée à la date de la
mission/tâche, indépendamment de tout lien avec le type de tâche concerné (aucune notion de
"quelle habilitation est requise pour quelle tâche" n'existe dans le modèle — à reconsidérer
si un besoin concret apparaît).

## Objectif

Vérification faite dans le code (pas une supposition) : `CamionORM`
(`api/models.py:61-92`) n'a aucun statut opérationnel, et `Employe`
(`api/models.py:278-292`) ne porte que `nom` — pas de téléphone, pas de compétence, pas de
disponibilité. Deux conséquences concrètes aujourd'hui : un camion en panne/en maintenance
reste sélectionnable pour une mission comme n'importe quel autre, et rien n'empêche
d'assigner un employé absent ou non habilité (ex. sans permis poids lourd) à une tâche qui
le requiert. Cette phase comble ce manque — des champs génériques à toute opération de
terrain, pas spécifiques à la logistique (voir la discussion sur la généralisation
sectorielle du modèle, [vision.md](../vision.md)).

## Décisions actées avec l'utilisateur avant codage

1. **Statut opérationnel du Camion** (enum : `EN_SERVICE` / `EN_MAINTENANCE` /
   `HORS_SERVICE`, défaut `EN_SERVICE`) — un camion `EN_MAINTENANCE`/`HORS_SERVICE` reste
   consultable (historique) mais n'apparaît plus dans les listes de camions
   disponibles/candidats (création manuelle de tâche, planification automatique
   [phase 13](phase-13-planification-automatique.md)).
2. **Téléphone sur `Employe`, pas sur `Utilisateur`.** Affiné en cours de conception :
   `Utilisateur` (compte applicatif, potentiellement un compte `employe` synthétique
   partagé posé en [phase 26](phase-26-comptes-equipe-multi-tenant.md), ex.
   `quai-4f8a2c@cubiqq.local`) n'est pas forcément une vraie personne identifiée ; `Employe`
   (voir `api/models.py:278`, "une personne affectée à une mission") l'est toujours — c'est
   donc là que le téléphone a un sens.
3. **Compétences/habilitations = liste structurée et datée sur `Employe`** (ex. permis
   poids lourd, CACES), chaque entrée avec une date d'expiration optionnelle — pas un champ
   texte libre, cohérent avec la règle "Modéliser pour l'accumulation"
   (development-rules.md) : une habilitation expirée doit pouvoir être détectée
   automatiquement, pas relue à l'œil dans du texte.
4. **Disponibilité = périodes d'indisponibilité déclarées** (congé, absence), pas un
   calendrier de disponibilité positif complet — plus simple à saisir (on déclare les
   exceptions, pas la norme) et suffisant pour le seul usage visé ici : avertir si un
   employé indisponible est affecté à une mission sur cette période.
5. **Jamais un blocage dur**, cohérent avec le principe déjà acté ailleurs dans le projet
   ("le calcul assiste, il ne bride jamais") : un camion hors service ou un employé
   indisponible/non habilité affecté à une mission produit un avertissement visible, pas un
   refus serveur — le terrain garde toujours la main (ex. un besoin exceptionnel documenté
   ne doit pas être bloqué par l'outil).

## Périmètre technique

- `api/models.py::CamionORM` : ajout `statut` (enum `StatutCamion`, défaut `EN_SERVICE`).
- `api/models.py::Employe` : ajout `telephone` (texte, optionnel).
- Nouvelle table `HabiliteEmploye` (`entreprise_id`, `employe_id`, `libelle` texte requis
  ex. "Permis poids lourd C", `expire_le` date optionnelle).
- Nouvelle table `IndisponibiliteEmploye` (`entreprise_id`, `employe_id`, `debut_le`,
  `fin_le`, `motif` texte optionnel).
- `api/routers/camions.py`, `api/routers/employes.py` : endpoints CRUD étendus/dédiés pour
  ces nouveaux champs/tables, scopés entreprise (voir
  [phase 24](phase-24-multi-tenant-fondations.md)).
- Avertissement informatif (jamais bloquant) affiché à la sélection d'un camion
  `EN_MAINTENANCE`/`HORS_SERVICE` ou d'un employé indisponible/dont l'habilitation requise
  a expiré, sur la création/édition d'une mission ou d'une tâche.

## Tâches

- [x] `CamionORM.statut` (migration + filtrage par défaut des listes "disponibles").
- [x] `Employe.telephone`, `HabiliteEmploye`, `IndisponibiliteEmploye` (migration).
- [x] Endpoints CRUD associés.
- [x] Avertissement informatif (non bloquant) sur affectation à risque.
- [x] Tests (filtrage, avertissement déclenché/absent selon les cas, isolation entreprise).

## Critères de validation (Definition of Done)

- Un camion `HORS_SERVICE` n'apparaît plus dans les listes de camions disponibles, mais
  reste consultable dans l'historique des missions passées.
- Affecter un employé indisponible ou sans l'habilitation requise à une mission produit un
  avertissement visible, sans jamais bloquer l'opération.
- Isolation entreprise vérifiée sur toutes les nouvelles tables.
- Aucune régression sur les phases 1 à 30.

## Notes de complétion (2026-09-19)

Backend : `StatutCamion` (`CamionORM.statut`, défaut `EN_SERVICE`) ; `Employe.telephone` ;
nouvelles tables `HabiliteEmploye`/`IndisponibiliteEmploye` (CRUD create/list/delete sous
`/employes/{id}/habilitations` et `/employes/{id}/indisponibilites`, pas de `PUT` — corriger
une saisie erronée se fait par suppression + recréation, même minimalisme que les
observations de la [phase 28](phase-28-clients-contraintes-trajet.md)). Migration
`544b497b998e`, testée upgrade/downgrade/upgrade.

Nouveau module `api/ressources.py` (même principe que
`api/stock_produits.py::avertissements_rupture_pour_tache`, phase 18) : calcule les
avertissements non bloquants, jamais persistés.
`MissionLecture.avertissements_ressources` est recalculé à **chaque lecture** (même
convention que `valeur_totale_eur`, phase 20) à partir des employés affectés et de la date de
la journée de la mission — les camions ne sont jamais concernés à ce niveau (`Mission` n'a
pas de camion, voir [phase 6](phase-6-missions-trajets.md)).
`TacheLecture.avertissements_ressources` n'est en revanche calculé qu'à la
création/modification (même convention que `avertissements_stock`, jamais recalculé sur un
`GET`) et couvre le camion de la tâche **et** son `execute_par_id` le cas échéant, à la date
de la journée de cette tâche (réutilise `journee_date_de_la_tache`, déjà écrit en phase 18).

Planification automatique ([phase 13](phase-13-planification-automatique.md)) : un camion
hors service/en maintenance est retiré silencieusement du pool `camion_ids_disponibles` avant
l'algorithme d'affectation — jamais un refus serveur, cohérent avec "reste consultable mais
n'apparaît plus dans les listes de candidats".

Flutter : `StatutCamion` (dropdown dans `CamionFormScreen`, badge dans `CamionsScreen`) ;
`telephone` sur `Employe` (champ optionnel dans le dialogue de `EmployesScreen`) ; le
sélecteur de camion de `TacheFormScreen` et la case à cocher "camions disponibles" de
`MissionFormScreen` (planification automatique) filtrent sur `StatutCamion.enService` — le
camion déjà sélectionné en édition reste toutefois visible même s'il est passé hors service
entre-temps, pour ne jamais faire disparaître silencieusement la sélection courante.
`avertissements_ressources` s'affiche en `SnackBar` à la création/modification d'une tâche
(fusionné avec `avertissements_stock`, même écran) et en bandeau persistant sur
`MissionDetailScreen` (recalculé à chaque lecture, contrairement à celui de la tâche).
Fixture de démo locale (`app/assets/demo_locale/donnees.json`) mise à jour avec
`"statut": "en_service"` sur chaque camion (champ requis côté modèle Dart, sans quoi
`Camion.depuisJson` aurait levé une exception au chargement de la démo hors-ligne).

**Décision non codée en Flutter, par analogie avec la [phase 29](phase-29-historique-valeur-client.md)** :
la gestion des habilitations/indisponibilités (créer/lister/supprimer une entrée) n'a **pas**
d'écran dédié dans l'app mobile — le backend est complet et testé, mais construire ces
sous-écrans dans Flutter maintenant aurait été du code jeté d'avance : ce sont des outils
manager, et le [pivot multi-tenant](phase-24-multi-tenant-fondations.md) acte déjà (phase 37,
recentrage worker) que l'app mobile perd ses écrans manager une fois le web en parité (phase
36). Reporté à la phase 35/36, même report que la fiche client de la phase 29.

296 tests backend existants + 15 nouveaux (`api/tests/test_ressources.py` et ajouts dans
`test_camions.py`/`test_planification_mission.py`/`test_isolation_multi_tenant.py`) au vert
(311 au total), mypy strict et ruff propres. Suite Flutter (57 groupes de tests) et
`flutter analyze` au vert après mise à jour des fixtures JSON de tests touchées par le nouveau
champ requis `Camion.statut`.
