# Phase 34 — Journal d'incidents opérationnels

**Statut : terminée**

## Objectif

Les phases 28/29 posent un journal d'observations structuré côté Client et Lieu
(`ObservationClient`, `ObservationLieu`) — mais rien de symétrique côté exécution de la
mission elle-même : aujourd'hui, un retard, un dommage constaté pendant le transport, ou un
accident n'a nulle part où être capturé de façon structurée (seul un "commentaire de
manquement" texte libre existe, sur la fiche client PDF de la
[phase 19](phase-19-fiches-pdf-logistiques.md) — non structuré, non daté indépendamment,
non exploitable pour de l'analyse). Cette phase applique le même principe d'accumulation
(voir [vision.md](../vision.md)) au côté opérationnel : Mission, Trajet, Tâche, Camion,
Bloc.

## Décisions actées avec l'utilisateur avant codage

1. **Un seul journal d'incidents opérationnels**, rattachable à une Mission, un Trajet,
   une Tâche, un Camion ou un Bloc (un seul de ces champs rempli par incident) — contexte
   plus homogène que Client/Lieu (tous liés à une même exécution terrain), justifiant une
   table unique plutôt que cinq tables séparées comme en phase 28 (à la différence de
   Client/Lieu qui ont des catégories d'observation différentes, voir phase 28).
2. **Catégorisé et daté**, comme tout le reste (voir development-rules.md, "Modéliser pour
   l'accumulation") — jamais un champ de texte libre isolé.
3. **Peut porter des pièces jointes** (photo du dommage, document) une fois
   [phase 33](phase-33-pieces-jointes-generiques.md) livrée — si codée avant, l'intégration
   se fait directement ; sinon l'Incident garde un renvoi textuel en attendant et la
   pièce jointe est ajoutée dans un second temps.
4. **Jamais bloquant** pour le calcul ou l'exécution — un incident est un constat, pas un
   verrou (cohérent avec le principe déjà acté ailleurs dans le projet).
5. *(Ajouté le 2026-09-17, avant codage, voir [phase 32](phase-32-couts-exploitation-marge.md))*
   **Un coût estimé optionnel** (`cout_estime_eur`, nullable) — un incident catégorisé
   `DOMMAGE` chiffré nourrit directement le calcul de marge de la phase 32, pas seulement
   un historique qualitatif.

## Périmètre technique

- Nouvelle table `IncidentOperationnel` (`entreprise_id`, `categorie` enum : `RETARD` /
  `DOMMAGE` / `ACCIDENT` / `AUTRE`, `constate_le` date/heure requise, `texte` requis,
  `cout_estime_eur` nullable, `mission_id`/`trajet_id`/`tache_id`/`camion_id`/`bloc_id` —
  exactement un non-nul, contrainte CHECK — `cree_par_id` FK Utilisateur).
- `api/routers/incidents.py` : CRUD standard, scopé entreprise, corbeille
  (`api/corbeille.py`) réutilisée.
- Affichage des incidents sur les écrans de détail Mission/Trajet/Tâche/Camion/Bloc
  concernés (Flutter et/ou web selon l'avancement de l'app web,
  [phase 35](phase-35-app-web-fondations.md)).

## Tâches

- [x] `IncidentOperationnel` (migration, contrainte CHECK "exactement un rattachement").
- [x] `api/routers/incidents.py` (CRUD, scopé entreprise, corbeille).
- [x] Intégration pièces jointes (phase 33 déjà livrée) — `INCIDENT` ajouté à
      `TypeEntitePieceJointe`.
- [ ] Affichage sur les écrans de détail concernés — reporté (voir notes de complétion).
- [x] Tests (CRUD, contrainte de rattachement unique, isolation entreprise, intégration marge).

## Critères de validation (Definition of Done)

- Un incident est toujours rattaché à exactement une entité (Mission/Trajet/Tâche/
  Camion/Bloc) — impossible d'en créer un orphelin ou ambigu.
- Un incident catégorisé `DOMMAGE` sur un Bloc apparaît dans l'historique de ce Bloc et,
  une fois le Bloc rattaché à un Lieu/Client (phase 28), contribue à une vue d'ensemble
  cohérente avec le reste du journal d'observations.
- Un `cout_estime_eur` renseigné sur un incident est repris par le calcul de marge de la
  [phase 32](phase-32-couts-exploitation-marge.md).
- Isolation entreprise vérifiée.
- Aucune régression sur les phases 1 à 33.

## Notes de complétion (2026-09-19)

- **Table unique avec cinq FK nullables** (`mission_id`/`trajet_id`/`tache_id`/`camion_id`/
  `bloc_id`) plutôt qu'une colonne polymorphique `(type_entite, entite_id)` comme
  `PieceJointeORM` — décision déjà actée dans le périmètre technique de cette phase (contexte
  homogène, contrairement à `PieceJointe` qui doit rester réellement polymorphique pour
  rester générique). Contrainte CHECK `ck_incident_rattachement_unique` en base
  (`(mission_id IS NOT NULL)::int + ... = 1`), doublée d'une validation Pydantic
  (`IncidentOperationnelEcriture._verifier_rattachement_unique`) qui échoue en 422 avant même
  d'atteindre la base — cohérent avec development-rules.md ("validation des entrées côté
  serveur systématique").
- **Contrairement à `ObservationClient`/`ObservationLieu`/`FraisTrajet` (faits constatés,
  jamais modifiés)**, `IncidentOperationnel` est éditable et passe par la corbeille
  (`supprime_le`/`modifie_le`, endpoints `PUT`/`DELETE`/`POST .../restaurer`) — explicitement
  demandé dans le périmètre technique ("CRUD standard ... corbeille réutilisée"), à la
  différence des autres journaux d'accumulation du projet. `api/corbeille.py` n'apporte ici
  que la constante `DELAI_RESTAURATION` : un incident n'a pas d'enfant, donc aucune fonction de
  cascade à réutiliser (même situation que `ClientORM`/`JourneeORM`).
- **`INCIDENT` ajouté à `TypeEntitePieceJointe` dans une migration séparée**
  (`ccdae1025196`, après `b5ed72a89883` qui crée la table) — même précaution que
  `RoleUtilisateur.ADMIN` en phase 24, même si aucune contrainte de cette migration ne
  référençait la valeur dans la même transaction (donc pas strictement requis ici,
  contrairement au cas ADMIN) : gardé par cohérence avec la note déjà écrite dans les
  complétions de la [phase 33](phase-33-pieces-jointes-generiques.md) annonçant ce découpage.
- **`api/marge.py` étendu avec `cout_incidents_trajet`/`cout_incidents_mission_directs`**,
  intégrés dans `cout_trajet`/`cout_mission` : un incident chiffré rattaché directement à un
  Trajet, une Mission, ou une Tâche (via son `trajet_id`, rattachement non ambigu) réduit la
  marge. **Décision prise en cours de codage, non explicitée dans les décisions actées** :
  les incidents rattachés à un Camion ou un Bloc sont volontairement exclus du calcul de
  marge — un camion/bloc n'appartient pas à un trajet unique (réutilisé dans le temps sur
  plusieurs trajets/missions), les y inclure inventerait une clé de répartition arbitraire.
  Même raisonnement déjà utilisé en phase 32 pour exclure les frais divers de trajet de la
  marge client. Testé explicitement (`test_incident_sur_camion_ou_bloc_nest_pas_repris_par_la_marge`).
- **Affichage sur les écrans de détail (Flutter/web) reporté**, comme la
  [phase 33](phase-33-pieces-jointes-generiques.md) avant elle : l'app web manager n'existe
  pas encore ([phase 35](phase-35-app-web-fondations.md) à faire) et l'app mobile doit perdre
  ses écrans manager à la [phase 37](phase-37-recentrage-app-mobile-worker.md) — construire un
  écran Flutter maintenant serait du travail jeté. La donnée est pleinement exploitable via
  l'API (`GET /incidents?mission_id=...` etc., un seul filtre à la fois ou combinés) dès que
  l'app web sera là.
- **`GET /incidents` sans aucun filtre renvoie tous les incidents actifs de l'entreprise**
  (pas seulement ceux d'une entité précise) — utile pour une future vue "tous les incidents
  récents" côté manager, cohérent avec `GET /clients`/`GET /camions` qui listent déjà sans
  filtre obligatoire.
- 365 tests backend au vert (346 + 19 de cette phase), mypy strict et ruff propres sur
  le code de cette phase (dette de lint préexistante non liée à cette phase laissée telle
  quelle, hors périmètre — `api/models.py` lignes 439/440/497).
- Migrations testées dans les deux sens (`alembic upgrade head` / `downgrade -2` /
  `upgrade head` à nouveau) sur la base Postgres réelle du projet.
