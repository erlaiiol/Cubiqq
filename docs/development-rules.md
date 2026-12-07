# Règles de développement

Ce document définit comment le code de ce projet doit être écrit, quelle que soit la phase ([voir docs/phase/](phase/)). Il s'applique à toute contribution, humaine ou assistée par IA. Objectif : produire un code de niveau senior, sûr, testable, et sans dette technique inutile.

## Principes transverses

- **Pas de sur-architecture.** Respecter strictement le périmètre défini par la phase en cours (voir [roadmap.md](roadmap.md) et [docs/phase/](phase/)). Ne pas introduire une dépendance, une abstraction ou une brique d'infra en avance sur la phase active.
- **Le noyau de calcul reste indépendant de l'UI et de l'infra** (voir [architecture.md](architecture.md)). Aucune logique métier dans les couches API/UI ; aucune dépendance du module `engine/` vers FastAPI, PostgreSQL, Flutter, ARKit/ARCore.
- **Toute contrainte dure de [optimization.md](optimization.md) doit être vérifiée par du code testé, jamais supposée respectée par construction.**
- **Fail loud, fail explicit.** Un cas invalide ou infaisable doit lever une exception ou retourner une erreur structurée — jamais un résultat silencieusement incorrect ou partiel présenté comme valide.
- **Trois lignes similaires valent mieux qu'une abstraction prématurée.** Ne pas généraliser avant d'avoir au moins 2-3 cas d'usage réels démontrant le besoin.
- **Pas de code mort, pas de flags de compatibilité ascendante, pas de commentaires "removed X".** Si quelque chose est obsolète, il est supprimé.
- **Commentaires uniquement sur le "pourquoi" non évident** (contrainte cachée, contournement d'un bug précis, choix de pondération dans le solveur). Jamais de commentaire qui répète ce que le code dit déjà.
- **Modéliser pour l'accumulation, pas seulement l'usage immédiat** (voir [vision.md](vision.md)). Toute contrainte/défaut/qualité/comportement constaté sur une entité (client, camion, bloc, trajet...) doit être un attribut structuré et daté — colonne typée pour un attribut stable (ex. hauteur de quai), entrée d'un journal d'observations catégorisé et daté pour un constat ponctuel — jamais un champ de texte libre non structuré comme unique support. Le texte libre reste acceptable en complément qualitatif d'un champ structuré (catégorie + date), jamais à sa place : l'objectif est de garder cette donnée exploitable par une future couche d'optimisation sans reconception a posteriori.

## Sécurité (transverse à toutes les phases)

- **Validation des entrées côté serveur systématique**, même si le client (Flutter) valide déjà — ne jamais faire confiance au client.
- **Aucune donnée sensible en clair** dans les logs, les messages d'erreur retournés au client, ou les commits (secrets, tokens, identifiants).
- **Requêtes paramétrées uniquement** — jamais de construction de requête SQL par concaténation/interpolation de chaînes (protection injection SQL).
- **Authentification/autorisation vérifiées à chaque endpoint** exposant une donnée ou une action ; pas de endpoint "de confiance" par omission.
- **Dépendances tenues à jour**, vulnérabilités connues surveillées (`pip-audit`, `flutter pub outdated` / audit équivalent) avant chaque phase impliquant une release.
- **Principe du moindre privilège** pour les accès base de données, clés API, comptes de service.
- Revue de sécurité explicite avant toute mise à disposition réelle aux employés (voir Definition of Done de la [phase 5](phase/phase-5-application-mobile.md)).

## Python (`engine/`, `api/`)

- **Type hints partout**, vérifiés avec `mypy` en mode strict. Pas de `Any` non justifié.
- **Dataclasses / Pydantic** pour toute structure de données du domaine — pas de dictionnaires non typés qui circulent dans le code métier.
- Style et lint : `ruff` (ou équivalent) en CI, zéro warning toléré sur le code nouveau.
- **Tests avec `pytest`**, un test par comportement/cas limite — pas de test qui vérifie plusieurs choses à la fois sans raison.
- Pas d'exceptions génériques attrapées silencieusement (`except Exception: pass` interdit). Toujours attraper le type précis attendu, ou laisser remonter.
- Gestion des unités (cm/m, kg) **explicite et cohérente** dans tout le code et la documentation — une confusion d'unité dans ce domaine (poids/volume de camion) est une source d'erreur critique.

## FastAPI

- Schémas Pydantic dédiés en entrée **et** en sortie de chaque endpoint (jamais de retour direct d'un modèle interne du domaine — éviter de fuiter des champs internes).
- Codes HTTP corrects et cohérents (400 validation, 404 ressource absente, 409 conflit, 422 payload invalide, 500 réservé aux erreurs serveur réelles).
- Gestion d'erreur centralisée (exception handlers), messages d'erreur utiles au client sans exposer de détails internes (stack traces, requêtes SQL, chemins de fichiers).
- Endpoints documentés (OpenAPI généré automatiquement, mais vérifier la pertinence des descriptions/exemples).

## PostgreSQL

- **Migrations versionnées** (Alembic ou équivalent) — jamais de modification manuelle de schéma en production.
- Contraintes d'intégrité portées par la base autant que possible (NOT NULL, FOREIGN KEY, CHECK) — la base est une ligne de défense, pas seulement le code applicatif.
- Index sur les colonnes de recherche/jointure fréquentes, mais pas d'index spéculatif sans besoin identifié.
- Transactions explicites pour toute opération multi-étapes qui doit rester atomique (ex. création d'un plan de chargement + ses lignes de placement).

## OR-Tools / CP-SAT (moteur d'optimisation)

- **Toujours vérifier le statut du solveur** (`OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `UNKNOWN`/timeout) avant d'utiliser une solution — ne jamais lire une solution sans avoir vérifié son statut.
- Budget de temps de résolution explicite et documenté (voir [optimization.md](optimization.md)) — jamais de résolution sans limite de temps en contexte opérationnel.
- **Revalidation post-solveur systématique** de toutes les contraintes dures sur la solution retournée, indépendamment de la confiance dans le solveur (double vérification, voir [phase 3](phase/phase-3-moteur-placement.md)).
- Documenter dans le code les choix de pondération de la fonction objectif (pourquoi tel poids pour le remplissage vs l'équilibrage, etc.) — ce sont des décisions métier, pas des détails d'implémentation anodins.

## Flutter / Dart

- Architecture en couches claire (présentation / logique métier locale / accès API) — pas de logique métier dans les widgets.
- Gestion d'état explicite et cohérente (un seul pattern choisi et respecté dans tout le projet — pas de mélange de solutions de state management sans raison).
- **Tous les états réseau gérés explicitement** : chargement, succès, erreur, absence de connexion. Jamais d'écran qui reste bloqué ou blanc sans retour utilisateur.
- Pas de secrets/clés API en dur dans le code source de l'app (utiliser une configuration injectée au build, jamais commitée).
- Tests widgets sur les parcours critiques (consultation d'un plan de chargement au minimum).
- Accessibilité et lisibilité prioritaires sur le terrain (contraste, taille de police, tolérance aux conditions d'usage réelles — extérieur, gants, luminosité variable) — cohérent avec l'exigence de simplicité de [product.md](product.md).

## ARKit / ARCore (règles historiques — fonctionnalité retirée en phase 37)

La mesure par caméra ([phase 8](phase/phase-8-ar-camera.md)) a été entièrement retirée du
code en [phase 37](phase/phase-37-recentrage-app-mobile-worker.md) (conséquence du
recentrage de l'app mobile sur la consultation terrain — le formulaire qui l'utilisait
n'existe plus côté mobile). Règles conservées ici à titre d'archive, applicables si cette
fonctionnalité était un jour réintroduite :

- **Toute mesure issue de la caméra est une estimation, jamais une valeur de confiance absolue** — toujours accompagnée d'une marge d'erreur et corrigeable manuellement par l'utilisateur.
- Repli systématique et testé vers la saisie manuelle en cas d'échec ou d'indisponibilité AR (appareil non compatible, LiDAR absent).
- Pas de traitement d'image envoyé à un service tiers sans nécessité et sans validation explicite (vie privée, confidentialité des données de l'entreprise cliente).

## Revue et tests

- Toute phase n'est considérée "terminée" que si sa Definition of Done (voir [docs/phase/](phase/)) est remplie, tests inclus.
- Mettre à jour la section "Notes de complétion" du fichier de phase correspondant une fois le code de la phase livré, avec les écarts et décisions prises.
