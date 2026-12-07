# Phase 24 — Fondations multi-tenant

**Statut : terminée**

## Objectif

Jusqu'ici, Cubiqq est un déploiement **mono-entreprise** : `EntrepriseORM` est une ligne
unique fixe (voir [phase 19](phase-19-fiches-pdf-logistiques.md)), et tout le modèle de
données (camions, blocs, missions, comptes...) appartient implicitement à ce seul
déploiement. Le produit évolue vers une offre à plusieurs entreprises clientes, chacune
isolée des autres, avec trois niveaux d'accès :

- **ADMIN** — l'opérateur de la plateforme (toi), pas rattaché à une entreprise cliente,
  gère les entreprises elles-mêmes (voir [phase 25](phase-25-api-admin-entreprises.md)).
- **RESPONSABLE_LOGISTIQUE** (manager/gestionnaire) — rattaché à une entreprise, accès
  complet en écriture sur les données de son entreprise uniquement.
- **EMPLOYE** — rattaché à une entreprise, lecture seule, provisionné par un manager de
  cette même entreprise (voir [phase 26](phase-26-comptes-equipe-multi-tenant.md)).

Cette phase pose les **fondations backend** de cette isolation — aucune fonctionnalité
visible nouvelle, mais un prérequis strict à tout ce qui suit (API admin, comptes équipe,
app web manager). Une régression d'isolation ici (une entreprise qui verrait les données
d'une autre) serait critique et doit être exclue par construction et par test, pas
seulement par convention de code.

## Décisions actées avec l'utilisateur avant codage

1. Trois rôles distincts : `ADMIN` (nouveau, `entreprise_id` NULL) / `RESPONSABLE_LOGISTIQUE`
   / `EMPLOYE` (ces deux derniers toujours rattachés à une entreprise).
2. `entreprise_id` devient obligatoire sur toute table métier existante rattachable à une
   entreprise : camions, blocs, produits, boîtes, journées, employés (fiches, distinctes des
   comptes `Utilisateur`), missions, trajets, arrêts, tâches, calculs, entreprise elle-même.
3. Aucune donnée de production réelle à migrer à ce jour (voir positioning.md — pas encore
   de client en usage réel) : les données de dev/démo existantes sont rattachées à une seule
   entreprise "par défaut" créée par la migration, pas de logique de migration multi-tenant
   complexe à construire.
4. `EntrepriseORM` (aujourd'hui singleton logo) devient la table `entreprises`,
   multipliable — le logo reste un champ de cette table, désormais par tenant.

## Périmètre technique

- `api/models.py` :
  - `EntrepriseORM` → table `entreprises` multipliable (id, `nom`, `actif`, `logo`,
    `logo_type_mime`, `cree_le`) ; suppression du principe d'ID fixe unique
    (`ID_PARAMETRES_ENTREPRISE` dans `api/entreprise.py` disparaît avec lui).
  - `RoleUtilisateur` : ajout de `ADMIN`.
  - `Utilisateur.entreprise_id` : FK `entreprises`, **nullable** (NULL uniquement pour
    `ADMIN`, NOT NULL pour les deux autres rôles — contrainte CHECK en base).
  - `entreprise_id` FK NOT NULL ajouté sur : `CamionORM`, `BlocORM`, `ProduitORM`,
    `BoiteORM`, `Journee`, `Employe`, `Mission`, `Trajet`, `Arret`, `Tache`, `CalculORM`.
- Migration Alembic dédiée : création `entreprises`, backfill d'une entreprise "Démo"
  absorbant toutes les lignes existantes, ajout des colonnes `entreprise_id` NOT NULL
  avec valeur par défaut temporaire (l'entreprise "Démo") puis suppression du défaut.
- Nouveau module `api/tenant.py` : dépendance FastAPI `entreprise_id_courante` extraite du
  JWT (nouveau claim `entreprise_id`, NULL pour `ADMIN`) — point de passage unique réutilisé
  par tous les routeurs pour scoper systématiquement leurs requêtes.
- `api/security.py` : le JWT émis par `/auth/connexion` et `/auth/lien/{jeton}` embarque
  désormais `entreprise_id` en plus du rôle.
- Revue exhaustive de **chaque routeur existant** (`camions`, `blocs`, `produits`, `boites`,
  `journees`, `employes`, `missions`, `trajets`, `arrets`, `taches`, `calculs`,
  `statistiques`, `fiches_pdf`, `corbeille`) : toute requête de lecture/écriture/suppression
  doit filtrer par `entreprise_id_courante` — une ressource d'une autre entreprise doit
  renvoyer 404 (jamais 403, pour ne pas confirmer son existence).
- `scripts/creer_utilisateur.py` : restreint à la création du tout premier compte `ADMIN`
  (bootstrap) — la création de comptes `RESPONSABLE_LOGISTIQUE` passe désormais par l'API
  admin ([phase 25](phase-25-api-admin-entreprises.md)).

## Tâches

- [x] Migration Alembic : table `entreprises`, backfill, `entreprise_id` sur les tables
      listées ci-dessus, contrainte CHECK sur `Utilisateur.entreprise_id`.
- [x] `RoleUtilisateur.ADMIN`.
- [x] `api/tenant.py` (dépendance d'extraction/scoping).
- [x] Claim `entreprise_id` dans le JWT (`api/security.py`).
- [x] Scoping de chaque routeur existant + tests d'isolation cross-tenant dédiés (pour
      chaque ressource : un compte de l'entreprise A ne lit ni ne modifie une ressource de
      l'entreprise B → 404).
- [x] `scripts/creer_utilisateur.py` restreint au bootstrap `ADMIN`.
- [x] Mise à jour de `scripts/seed_demo.py` pour créer explicitement une (ou plusieurs)
      entreprise(s) de démo.

## Critères de validation (Definition of Done)

- Aucune requête, sur aucun endpoint existant, ne peut lire ou modifier une ressource
  n'appartenant pas à l'entreprise du compte authentifié — vérifié par des tests dédiés
  couvrant chaque type de ressource, pas seulement un échantillon.
- Un compte `ADMIN` n'a par construction accès à aucune ressource métier tenant-scoped
  (seulement aux routes admin de la [phase 25](phase-25-api-admin-entreprises.md)).
- La migration s'exécute sur une base fraîche, le backfill est vérifié par requête SQL
  directe (toutes les lignes existantes rattachées à l'entreprise "Démo").
- Aucune régression sur les phases 1 à 23.

## Notes de complétion (2026-09-17)

- **Deux migrations plutôt qu'une** (`a3f7c8e1d9b2` puis `763597bf6f73`) : Postgres interdit
  d'utiliser une valeur d'ENUM tout juste ajoutée (`ADMIN`) dans la même transaction que celle
  qui l'a ajoutée — la contrainte `ck_utilisateur_entreprise_coherente_avec_role` qui la
  référence doit donc être créée dans une transaction ultérieure. `migrations/env.py` est
  passé à `transaction_per_migration=True` pour que ces deux révisions restent applicables en
  une seule commande `alembic upgrade head` (chacune dans sa propre transaction), plutôt que
  d'exiger deux invocations manuelles.
- **`api/tenant.py::entreprise_id_courante`** relit `Utilisateur.entreprise_id` en base à
  chaque requête (dépendance sur `obtenir_utilisateur_courant`) plutôt que de faire confiance
  au claim `entreprise_id` du JWT — celui-ci est bien embarqué (tâche actée), mais uniquement
  à titre d'information/d'audit, jamais comme source de vérité pour le scoping (cohérent avec
  "ne jamais faire confiance au client").
- **Gaps d'isolation supplémentaires trouvés et corrigés en cours de route**, hors du
  périmètre technique initial mais couverts par la Definition of Done ("aucune requête... ne
  peut lire ou modifier une ressource n'appartenant pas à l'entreprise") :
  - `BlocEcriture.camion_id` et chaque `produit_id` de `BlocEcriture.composition` sont
    désormais validés comme appartenant à l'entreprise courante à l'écriture
    (`api/routers/blocs.py::_verifier_references_ou_404`) — sans quoi un bloc aurait pu
    référencer un camion/produit d'une autre entreprise, relu sans filtre de tenant par
    `api/valorisation.py`/`api/fiches_pdf.py`.
  - `BoiteEcriture.capacites[].produit_id` est validé de la même façon
    (`api/routers/boites.py::_remplacer_capacites`).
  - `api/composition.py::charger_catalogue`/`stock_utilise_par_boite` et
    `api/stock_produits.py::mouvements_pendants`/`solde_minimum_projete` (agrégats globaux
    avant cette phase) prennent désormais `entreprise_id` en paramètre.
  - `api/statistiques.py` (agrégats comptables) scopé par `entreprise_id`.
- **`Journee`** : la contrainte `UNIQUE(date)` devient `UNIQUE(entreprise_id, date)`
  (`uq_journee_entreprise_date`) — deux entreprises doivent pouvoir avoir chacune une journée
  à la même date calendaire.
- Test dédié (`api/tests/test_isolation_multi_tenant.py`) couvrant, pour chaque type de
  ressource listé au périmètre technique : lecture, liste, modification, suppression,
  référencement comme parent d'une nouvelle ressource, fiches PDF, vues SVG de calcul, logo
  d'entreprise, statistiques, et l'absence d'accès `ADMIN` aux ressources tenant-scoped.
  219 tests déjà existants toujours au vert sans modification de leur intention (seules les
  fixtures de `api/tests/conftest.py` ont changé, pour créer une entreprise sous-jacente).
