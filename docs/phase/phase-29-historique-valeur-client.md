# Phase 29 — Historique et valeur du client

**Statut : terminée (backend) — affichage reporté à la phase 35/36**

*(Note ajoutée après codage, 2026-09-19)* Le backend (modèle, migration, agrégation,
endpoints) est complet et testé. L'affichage de la fiche client n'a **pas** été ajouté à
l'app Flutter : contrairement au [phase 28](phase-28-clients-contraintes-trajet.md) (où
seule la *consultation* d'une contrainte de Lieu, déjà créée côté web/API, avait sa place
sur l'écran terrain d'un trajet), la fiche client 360° est un outil d'analyse **manager**
(valeur, tendance, relation) — jamais un besoin de l'app terrain. Or la
[phase 37](phase-37-recentrage-app-mobile-worker.md) acte que l'app mobile se recentre sur
le rôle `EMPLOYE` et retire les écrans manager une fois le web en parité
([phase 35](phase-35-app-web-fondations.md)/[36](phase-36-app-web-parite-manager.md)) :
construire cet écran dans Flutter maintenant reviendrait à écrire du code manager
directement promis à la suppression. La donnée est vérifiée par les tests API (comparaison
avec un calcul manuel, voir `api/tests/test_historique_client.py`), pas encore par un
écran — l'affichage attend l'app web.

## Objectif

La [phase 28](phase-28-clients-contraintes-trajet.md) pose `Client`, `Lieu` et le journal
d'observations. Cette phase exploite ce socle — combiné aux missions/trajets/tâches déjà
existants (phases 6, 13) et à la valorisation déjà posée en
[phase 20](phase-20-prix-produits-boites-valorisation.md) — pour donner au manager une
**fiche client à 360°** : un résultat chiffré de la valeur du client pour l'entreprise, qui
a livré/rencontré ce client dans le passé, et un état de la relation — la première
application concrète de l'ambition d'accumulation de données décrite dans
[vision.md](../vision.md).

Trois besoins exprimés, traités séparément ci-dessous car de nature différente :

1. **Historique des livraisons et valeur chiffrée** — dérivable des données déjà
   existantes (aucune nouvelle donnée à saisir, un calcul en plus).
2. **Historique des employés rencontrés** — nécessite un rattachement plus précis que ce
   que le modèle actuel permet (voir décision 2 ci-dessous).
3. **Affinités employé↔client et état de la relation** — pour partie un calcul, pour
   partie un jugement humain qu'on choisit de tracer plutôt que de laisser informel (voir
   décision 3 ci-dessous).

## Décisions actées avec l'utilisateur avant codage

1. **Historique de livraisons et valeur chiffrée = entièrement dérivés**, jamais stockés
   redondamment. Le Client est relié à ses livraisons via `Lieu` (un Lieu du Client) →
   `Arret` → `Tache` (dépôt/récupération) → `Bloc`/composition → valorisation
   ([phase 20](phase-20-prix-produits-boites-valorisation.md)). Pas de nouvelle table de
   faits, uniquement une requête d'agrégation exposée par un nouvel endpoint (cohérent
   avec le pattern déjà utilisé en [phase 21](phase-21-statistiques-comptables.md)).
2. **Nouveau rattachement `Tache.execute_par_id`** (FK `Employe`, nullable) : le modèle
   actuel ne relie un employé qu'à la mission entière (`Mission.employes`), pas à une
   tâche précise — insuffisant pour savoir *qui* a réellement rencontré un client à un
   arrêt donné quand plusieurs employés sont sur la même mission. Décision : ajouter ce
   rattachement maintenant plutôt que de le reporter, car c'est la donnée qui rend
   l'historique "employés rencontrés" exact plutôt qu'approximatif.
3. **État de la relation = calcul + statut manuel, combinés.** Des indicateurs chiffrés
   (valeur totale, fréquence des livraisons, tendance récente) sont calculés et affichés à
   titre informatif ; un champ `statut_relation` (enum : `BONNE` / `NEUTRE` / `DIFFICILE` /
   `A_RISQUE`, nullable) reste ajustable manuellement par le manager en les consultant —
   cohérent avec le principe déjà acté ailleurs dans le projet ("le calcul assiste, il ne
   bride jamais", voir [phase 9](phase-9-optimisations-avancees.md)/
   [phase 11](phase-11-rejeu-trajet.md)) : le calcul informe, l'humain tranche.
4. **Affinité employé↔client = extension du journal d'observations**, pas une nouvelle
   entité : `ObservationClient` (posée en phase 28) gagne un champ `employe_id` (FK
   `Employe`, nullable) — une observation catégorisée `COMPORTEMENT` avec `employe_id`
   rempli capture "tel employé s'entend bien avec ce client", datée et attribuable, comme
   n'importe quelle autre observation.
5. *(Ajouté le 2026-09-17, avant codage)* **`Tache` gagne `debute_le`/`termine_le`**
   (horodatages réels, nullables), en plus de `execute_par_id` — constaté en vérifiant
   `api/models.py::Tache` : seuls `cree_le`/`modifie_le` existent aujourd'hui, des
   métadonnées d'enregistrement (quand la ligne a été écrite en base), pas d'exécution
   terrain (quand le chargement/dépôt a réellement eu lieu). Sans ces deux champs, aucune
   mesure de retard ou de durée réelle n'est possible pour l'historique du client — ni,
   plus largement, pour toute future analyse d'efficacité (voir vision.md, "Ambition à
   moyen terme").

## Périmètre technique

- `api/models.py::Tache` : ajout `execute_par_id` (FK `Employe`, nullable — nullable
  car une tâche générée par la planification automatique de la
  [phase 13](phase-13-planification-automatique.md) n'a pas d'exécutant assigné avant le
  terrain) et `debute_le`/`termine_le` (`DateTime(timezone=True)`, nullables — renseignés
  par l'app terrain au moment réel de l'exécution, pas à la création de la tâche).
- `api/models.py::ObservationClientORM` (phase 28) : ajout `employe_id` (FK `Employe`,
  nullable).
- `api/models.py::ClientORM` (phase 28) : ajout `statut_relation` (enum nullable).
- Nouveau module `api/historique_client.py` : requêtes d'agrégation — valeur totale
  livrée (réutilise `api/valorisation.py`), nombre de livraisons, tendance sur une
  fenêtre glissante (ex. 6 derniers mois vs 6 précédents), liste des employés rencontrés
  avec fréquence (dérivée de `Tache.execute_par_id` sur les tâches aux arrêts des Lieux du
  client).
- `api/routers/clients.py` (phase 28) : nouvel endpoint `GET /clients/{id}/historique`
  (agrégats ci-dessus) et `PATCH /clients/{id}/statut-relation` — un sous-chemin dédié plutôt
  qu'un `PATCH /clients/{id}` générique : `statut_relation` n'appartient délibérément pas à
  `ClientEcriture`, pour qu'un `PUT` complet sur le reste de la fiche ne puisse jamais
  l'écraser silencieusement s'il n'est pas renvoyé.
- Flutter/web : affichage de la fiche client (valeur, fréquence, tendance, employés
  rencontrés, statut ajustable, liste des observations) — **reporté**, voir la note de
  statut en tête de ce document : la [phase 37](phase-37-recentrage-app-mobile-worker.md)
  acte que l'app mobile se recentre sur le rôle `EMPLOYE` et retire les écrans manager une
  fois le web en parité, donc cet écran manager n'a sa place que côté
  [phase 35](phase-35-app-web-fondations.md)/[36](phase-36-app-web-parite-manager.md), pas
  dans Flutter dès maintenant.

## Tâches

- [x] `Tache.execute_par_id`, `debute_le`, `termine_le` (migration + validation :
      `execute_par_id` doit appartenir à la même mission que la tâche).
- [x] `ObservationClientORM.employe_id`, `ClientORM.statut_relation` (migration
      `e58763c7d9cb_historique_valeur_client.py`).
- [x] `api/historique_client.py` (valeur, fréquence, tendance, employés rencontrés).
- [x] `GET /clients/{id}/historique`, `PATCH /clients/{id}/statut-relation`.
- [ ] Affichage de la fiche client — **reporté à la phase 35/36** (voir note de statut
      ci-dessus ; la donnée est déjà disponible côté API dès maintenant).
- [x] Tests (agrégation correcte sur un jeu de données à plusieurs missions/lieux/employés
      — `api/tests/test_historique_client.py` —, isolation entreprise dans
      `test_isolation_multi_tenant.py`, `execute_par_id` rejeté si l'employé n'appartient
      pas à la mission de la tâche).

## Critères de validation (Definition of Done)

- [ ] La fiche d'un Client **affiche** une valeur totale livrée et un nombre de livraisons
      cohérents avec les missions/tâches réellement associées à ses Lieux — l'agrégation
      elle-même est vérifiée par comparaison avec un calcul manuel sur un jeu de données de
      test (`GET /clients/{id}/historique`), mais aucun écran ne l'affiche encore (reporté
      à la phase 35/36).
- [x] La liste des employés ayant rencontré un client reflète `Tache.execute_par_id`, pas
      l'ensemble des employés de la mission.
- [x] Le manager peut consulter les indicateurs calculés et ajuster `statut_relation`
      indépendamment (`PATCH /clients/{id}/statut-relation`) ; aucun des deux ne bloque ou
      n'écrase l'autre (vérifié : un `PUT` complet sur le reste de la fiche ne réinitialise
      pas `statut_relation`, qui n'appartient pas à `ClientEcriture`).
- [x] Une observation peut être attribuée à un employé précis (`employe_id`) et apparaît
      dans l'historique du client.
- [x] Isolation entreprise vérifiée (aucune donnée d'une autre entreprise n'entre dans le
      calcul — `entreprise_id` filtré à chaque jointure de `historique_client`, couvert par
      `test_isolation_multi_tenant.py`).
- [x] Aucune régression sur les phases 1 à 28 — suite backend (294 tests) au vert.
