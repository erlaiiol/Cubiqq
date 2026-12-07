# Phase 35 — App web "data" (manager) — fondations

**Statut : terminée**

## Objectif

L'app mobile Flutter mélange aujourd'hui deux usages très différents dans une seule
interface : la saisie/gestion de données par le responsable logistique (formulaires
camion/bloc/produit/boîte/mission...) et la consultation terrain par l'employé. Le nouveau
besoin exprimé sépare ces deux usages en deux clients distincts :

- Une **app web "data"**, pensée pour le manager au clavier/souris, façon classeur Excel
  multi-onglets — un onglet par classe d'objet (Camions, Blocs, Produits, Boîtes, Clients,
  Missions/Trajets, Journées, Comptes équipe...).
- L'app mobile, recentrée sur la consultation terrain (voir
  [phase 37](phase-37-recentrage-app-mobile-worker.md)).

Cette phase pose uniquement les **fondations techniques** du nouveau client web —
authentification, layout multi-onglets, une grille de données fonctionnelle sur au moins
un onglet de référence — la parité fonctionnelle complète avec les écrans manager de
Flutter est le périmètre de la [phase 36](phase-36-app-web-parite-manager.md).

## Décisions actées avec l'utilisateur avant codage

1. **Stack : React + TypeScript**, avec une bibliothèque de grille de données dédiée (ex.
   TanStack Table) — préféré à Flutter Web pour ce cas d'usage précis (UX dense façon
   tableur, écosystème de grilles HTML plus mature), au prix d'un deuxième client à
   maintenir en plus de Flutter (accepté).
2. Le web consomme la **même API FastAPI** que Flutter — aucune nouvelle brique backend
   dédiée au web, seulement du CORS et un client HTTP côté web.

## Périmètre technique

- Nouveau répertoire `web/` à la racine du dépôt (React + TypeScript + Vite), aux côtés de
  `app/` (Flutter) et `api/` (backend) — cohérent avec le découplage déjà en place entre
  `engine/`, `api/` et les clients (voir architecture.md).
- Client HTTP web : appelle les mêmes endpoints REST que `app/lib/api/api_client.dart` ;
  JWT stocké côté navigateur (`localStorage`/mémoire, jamais en clair dans l'URL),
  `entreprise_id`/rôle décodés du JWT pour l'affichage conditionnel (manager uniquement —
  `RESPONSABLE_LOGISTIQUE`, cohérent avec le garde-fou déjà appliqué côté Flutter).
- `api/main.py` : configuration CORS explicite pour l'origine du nouveau client web
  (domaine à définir selon l'hébergement retenu).
- Layout de référence : navigation par onglets (un onglet = une classe d'objet), écran de
  connexion réutilisant `/auth/connexion` existant.
- Une grille de données fonctionnelle sur **un seul onglet de référence** pour valider le
  pattern (proposition : Camions, l'entité la plus simple du modèle) — lecture + création +
  édition + suppression en ligne dans la grille, avant de dupliquer le pattern aux autres
  onglets en phase 36.
- Tests (composants critiques : authentification, rendu de la grille de référence).

## Tâches

- [x] Initialisation du projet `web/` (React + TypeScript + Vite).
- [x] Client HTTP + gestion du JWT (stockage, décodage rôle/entreprise, redirection si non
      authentifié ou rôle insuffisant).
- [x] CORS backend pour le nouveau client.
- [x] Layout multi-onglets (structure de navigation, même si un seul onglet fonctionnel à
      ce stade).
- [x] Grille de données fonctionnelle (CRUD) sur l'onglet Camions.
- [x] Tests (authentification, garde-fou de rôle, CRUD sur la grille de référence).

## Critères de validation (Definition of Done)

- Un manager se connecte depuis le web avec ses identifiants existants et accède à
  l'onglet Camions ; un compte `EMPLOYE` ou `ADMIN` est refusé (l'app web est
  manager-only à ce stade).
- Créer/éditer/supprimer un camion depuis la grille web se reflète immédiatement côté
  Flutter (même backend, même source de vérité) et inversement.
- Aucune régression sur les phases 1 à 34 côté Flutter/backend.

## Notes de complétion (2026-09-19)

- **Le rôle n'est pas décodé du JWT** — contrairement à ce que décrivait le périmètre
  technique ci-dessus. `creer_jeton_acces` (`api/security.py`) n'embarque que `sub` et
  `entreprise_id` dans le payload, jamais `role`. Le web appelle `GET /auth/moi` (déjà
  existant, voir `api/routers/auth.py`) juste après la connexion pour obtenir le rôle et
  déclencher le garde-fou (`RequireManager`) — un aller-retour réseau de plus qu'un décodage
  local, mais aucune information de rôle n'est disponible autrement côté client sans modifier
  le payload du jeton (hors périmètre de cette phase). Pour la même raison, `entreprise_id`
  n'est pas non plus décodé côté web : rien ne l'affiche encore, le scoping reste
  entièrement porté par le serveur (`api/tenant.py`), cohérent avec "ne jamais faire
  confiance au client".
- **`@tanstack/react-table` fixé en version 8** (`^8.21.3`), pas la 9 (dernière publiée au
  moment de l'installation) — la v9 est une réécriture avec une API différente
  (`createCoreRowModel`, composant `ReactTable` plutôt que le hook `useReactTable`), non
  documentée de la même façon et non ce à quoi la décision actée ("TanStack Table") faisait
  référence.
- **CORS** : aucune modification de `api/config.py`/`api/main.py` n'a été nécessaire pour le
  développement — `cors_allow_any_localhost_port` (déjà en place pour Flutter Web) couvre
  aussi `http://localhost:5173` (port par défaut de Vite), vérifié par un aller-retour
  `OPTIONS` réel avec `Origin: http://localhost:5173` contre l'API. Un domaine de production
  explicite reste à ajouter à `cors_origins` le jour où le web est réellement hébergé (hors
  périmètre tant qu'aucun hébergement n'est choisi, cohérent avec le commentaire déjà présent
  dans `api/config.py`).
- **`enum` TypeScript proscrit par `erasableSyntaxOnly`** (activé par défaut dans le
  `tsconfig.app.json` généré par le template Vite officiel) — `RoleUtilisateur`/`StatutCamion`
  modélisés en objet `as const` + type union dérivé plutôt qu'un `enum` classique, seule forme
  entièrement effaçable à la compilation acceptée par cette option.
- **Grille de référence (Camions) volontairement limitée aux champs scalaires** du
  `CamionEcriture` (nom, dimensions, poids, statut) — `essieux`/`contraintes`/
  `contraintes_essieux` (listes/objets imbriqués) ne sont pas éditables depuis la grille à ce
  stade : la création envoie des listes vides, l'édition préserve les valeurs existantes du
  camion chargé sans les exposer. Une édition de ces champs imbriqués dans une grille tableur
  est un problème d'UX à part entière, hors périmètre "fondations" de cette phase — à traiter
  en phase 36 avec le reste de la parité manager.
- **Suppression non confirmée par corbeille côté web** : `DELETE /camions/{id}` est un vrai
  hard delete côté API (pas de `supprime_le`/restauration pour `CamionORM`, contrairement à
  `IncidentOperationnelORM` de la phase 34) — le web se contente d'une confirmation
  `window.confirm` avant l'appel, aucune récupération possible ensuite, cohérent avec le
  comportement déjà existant côté Flutter pour cette même entité.
- **Vérifié en conditions réelles** (pas seulement les tests composants) : API démo
  (`cubiqq_demo`, seedée via `scripts/seed_demo.py`) lancée sur le port 8001, serveur de dev
  Vite sur le port 5173, flux complet `OPTIONS`/`POST /auth/connexion`/`GET /auth/moi`/
  `GET /camions`/`POST /camions`/`PUT /camions/{id}`/`DELETE /camions/{id}` exécuté via
  `curl` avec l'en-tête `Origin: http://localhost:5173` pour reproduire exactement les
  requêtes émises par le navigateur — CORS et contrat API confirmés fonctionnels de bout en
  bout. Un test visuel réel en navigateur n'a pas pu être fait dans cet environnement (pas
  d'affichage disponible) — à faire par l'utilisateur avant de considérer l'UI elle-même
  validée visuellement (`make web-dev`).
- **15 tests composants** (`web/src/**/*.test.tsx`, Vitest + Testing Library) : authentification
  (connexion réussie, jeton invalide/expiré nettoyé, déconnexion), garde-fou de rôle
  (`RequireManager` — chargement, non authentifié, `EMPLOYE`/`ADMIN` refusés,
  `RESPONSABLE_LOGISTIQUE` accepté), CRUD complet de la grille Camions (liste, liste vide,
  création, édition, suppression avec/sans confirmation). `tsc -b` et `vite build` propres,
  `oxlint` sans erreur (deux avertissements non bloquants sur des patterns React standards :
  export d'un hook `useAuth` aux côtés de son `AuthProvider`, et `setState` dans l'effet de
  bootstrap de l'authentification — tous deux le pattern usuel pour ce cas d'usage).
- **Références au `Makefile` corrigées** : les cibles `web-*`/`dev-full` posées par avance
  (avant que `web/` existe) pointaient vers `docs/phase/phase-34-app-web-fondations.md` et
  mentionnaient "phase 34" — un nom de fichier issu d'une numérotation antérieure au
  renumérotage qui a inséré le [journal d'incidents opérationnels](phase-34-journal-incidents-operationnels.md)
  à la position 34. Corrigées vers `phase-35-app-web-fondations.md`/"phase 35" pour ne plus
  pointer vers un fichier inexistant.
