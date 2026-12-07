# Phase 12 — Sécurité, fiabilité, revue des accès concurrents

**Statut : terminé** — les 3 constats de sévérité haute/moyenne sont corrigés et vérifiés réellement ; le constat de sévérité basse (§4) reste documenté mais volontairement non corrigé (voir notes), le coût jugé disproportionné pour une fenêtre de course aussi improbable à ce stade. **Addendum (2026-08-25)** : un bug de fiabilité distinct, remonté par l'utilisateur en usage réel après la clôture initiale de cette phase, a été diagnostiqué et corrigé — voir §5.

## Objectif

Audit transversal du backend (authentification/autorisation, gestion des secrets, cohérence de la corbeille, accès concurrents) — pas une nouvelle fonctionnalité, une revue pour trouver et corriger de vrais bugs avant qu'ils ne posent problème en usage réel.

## Périmètre technique

- Authentification/autorisation (`api/security.py`, `api/routers/auth.py`, `api/config.py`).
- Mécanisme de corbeille et ses cascades (`api/corbeille.py`, `api/routers/journees.py`/`missions.py`/`trajets.py`).
- Script de purge physique (`scripts/purger_corbeille.py`) face aux accès concurrents.
- Couverture des dépendances d'authentification sur l'ensemble des endpoints.

## Constats

### 1. Secret JWT par défaut, sans garde-fou (sévérité haute) — corrigé

`api/config.py` définit `jwt_secret` avec une valeur par défaut en dur (`"changez-moi-en-production-avec-un-secret-genere-aleatoirement"`). Si `CUBIQQ_JWT_SECRET` n'est jamais positionnée (aucune vérification ne l'imposait), l'application démarrait silencieusement avec ce secret — public dans le code source — permettant de forger un jeton JWT valide pour n'importe quel compte, y compris responsable logistique. **Décision actée avec l'utilisateur** : avertissement bien visible au démarrage plutôt qu'un échec bloquant, pour ne pas casser `make dev`/`make demo` tant qu'aucun environnement de production réel n'existe — à durcir en échec bloquant le jour où il en existera.

### 2. L'inscription auto-attribue le rôle responsable logistique (sévérité haute) — corrigé

`POST /auth/inscription` (`api/routers/auth.py`) acceptait `role` tel que fourni par l'appelant, sans restriction. Pire : `app/lib/screens/login_screen.dart` codait en dur `RoleUtilisateur.responsableLogistique` pour **toute** inscription — n'importe qui ouvrant l'app et s'inscrivant obtenait le rôle complet (écriture sur tout : camions, blocs, missions...), jamais le rôle employé. C'était le comportement réel de l'app livrée, pas une simple faille théorique côté API. **Décision actée avec l'utilisateur** : supprimer l'inscription libre-service entièrement plutôt que de simplement changer le rôle par défaut — cohérent avec une petite équipe interne où les comptes ne sont pas censés s'auto-créer.

### 3. La restauration en cascade de la corbeille résiste les suppressions indépendantes (sévérité moyenne, intégrité des données) — corrigé

`api/corbeille.py::marquer_cascade_journee`/`marquer_cascade_mission`/`marquer_cascade_trajet` mettaient à jour `supprime_le` de **tous** les enfants d'un parent sans condition. Scénario réel : un utilisateur met une Mission à la corbeille volontairement (`supprime_le = T1`), puis plus tard met toute la Journée à la corbeille (`supprime_le = T2` sur la Journée et — à tort — écrasement de `T1` par `T2` sur la Mission déjà supprimée). En restaurant ensuite la Journée, la Mission indépendamment supprimée réapparaissait comme active — alors que l'utilisateur l'avait délibérément supprimée avant. Bug silencieux, jamais couvert par les tests existants (qui ne testaient que le cas nominal : tout supprimé/restauré ensemble).

### 4. Purge physique face à une restauration concurrente (sévérité basse, fenêtre de course très étroite)

`scripts/purger_corbeille.py` supprime physiquement en une seule transaction ; une restauration lancée exactement pendant l'exécution du script, sur une ressource à la limite des 7 jours, pourrait voir ses enfants supprimés physiquement alors que le parent est restauré actif (mission active mais trajets/tâches disparus). Fenêtre de course extrêmement étroite (le script est une action manuelle et délibérée, jamais planifiée), et nécessite une coïncidence improbable. **Documenté, non corrigé** — le coût d'un vrai verrouillage distribué n'est pas justifié à ce stade pour une fenêtre aussi improbable sur un outil interne à petite équipe.

### 5. Gel complet de l'interface au clic sur une mission (sévérité haute, UX/fiabilité) — corrigé, addendum du 2026-08-25

Retour utilisateur en mode démo : cliquer sur une tournée dans l'onglet Missions rendait l'app totalement inerte — plus aucun clic possible nulle part, seul le bouton "précédent" du navigateur fonctionnait. Non reproduit dans un premier temps via des tests automatisés ciblant uniquement `MissionDetailScreen` en isolation (tout restait interactif). Reproduit et diagnostiqué en construisant un test qui rejoue le chemin de navigation réel **depuis la coquille de l'app** (`home_shell.dart`) plutôt que depuis l'écran seul : `HomeShell` garde Camions/Blocs/Missions montés simultanément via un `IndexedStack` (pour préserver leur état en changeant d'onglet) ; chacun de ces écrans pose un `FloatingActionButton` sans `heroTag` explicite. Flutter attribue alors le **même tag par défaut** à tous — un `FloatingActionButton` s'enveloppe automatiquement dans un `Hero` avec ce tag dès qu'il n'est pas fourni. Dès qu'un `Navigator.push` a lieu depuis cette coquille (ouvrir le détail d'une mission), le contrôleur de transition scanne le sous-arbre de la route de départ à la recherche de Heroes à faire voler, y trouve plusieurs Heroes portant le même tag (les FAB des onglets inactifs, toujours montés) et lève `FlutterError: There are multiple heroes that share the same tag within a subtree` — l'erreur elle-même n'est pas fatale au sens strict, mais son traitement en cascade (le contrôleur de transition ne se termine jamais proprement) laissait l'app dans un état où plus aucune interaction ne pouvait aboutir. Corrigé en ajoutant `heroTag: null` (désactive l'animation Hero pour ce bouton, ce que l'app n'utilisait de toute façon jamais) sur les 7 écrans du projet posant un `FloatingActionButton` (`camions_screen.dart`, `blocs_screen.dart`, `missions_screen.dart`, `mission_detail_screen.dart`, `trajet_detail_screen.dart`, `employes_screen.dart`, `journees_screen.dart`) — pas seulement les 3 impliqués dans l'`IndexedStack`, par précaution contre la même collision sur d'autres combinaisons d'écrans empilés.

### Points vérifiés sans anomalie

- Toutes les requêtes SQL passent par l'ORM SQLAlchemy (aucune concaténation de chaînes) — pas d'injection SQL.
- Chaque endpoint CRUD des routers vérifiés porte une dépendance d'authentification (aucun endpoint de données exposé sans jeton).
- Mots de passe hachés avec bcrypt ; jetons JWT avec expiration et algorithme explicitement restreint (pas de vulnérabilité `alg: none`).
- Jeton stocké côté app via `flutter_secure_storage` (Keychain/Keystore), pas en clair.
- Messages d'erreur globaux (`api/exceptions.py`) ne fuient jamais de trace interne (SQL, chemins, stack trace) au client.
- Contraintes d'unicité en base (email, date de journée, rang par trajet) : les races de type "vérifier puis insérer" sont rattrapées par ces contraintes (`IntegrityError` → 409), pas de duplication possible malgré l'absence de verrou applicatif.
- Les transitions de statut de mission (`demarrer`/`cloturer`) ne sont pas verrouillées, mais une double exécution concurrente produit le même résultat final (idempotent) — pas de corruption possible.

## Tâches

- [x] Avertissement bien visible au démarrage si le secret JWT par défaut est utilisé.
- [x] Suppression de l'inscription libre-service (API + app Flutter) ; script `scripts/creer_utilisateur.py` pour créer un compte directement en base.
- [x] Correction de la restauration en cascade pour ne pas résister les suppressions indépendantes.
- [x] Tests de non-régression pour chaque correction.
- [x] *(Addendum 2026-08-25)* Diagnostic et correction du gel d'interface au clic sur une mission (collision de `heroTag` par défaut, voir §5).

## Critères de validation (Definition of Done)

- Un déploiement sans `CUBIQQ_JWT_SECRET` positionnée logue un avertissement impossible à manquer, visible immédiatement même quand la sortie standard est redirigée vers un fichier.
- Il n'existe plus de chemin d'inscription libre-service, ni côté API ni côté app.
- Une ressource supprimée indépendamment avant la suppression de son parent reste supprimée après restauration du parent, à tous les niveaux de la corbeille (Journée→Mission, Mission→Trajet, Trajet→Arrêt/Tâche).
- Aucune régression sur les phases 1 à 11.

## Notes de complétion

### Secret JWT (`api/config.py`)

`avertir_si_secret_jwt_par_defaut` compare `settings.jwt_secret` à la constante `JWT_SECRET_PAR_DEFAUT` et, si égaux, logue un avertissement (`logger.warning`) et l'affiche aussi via `print(..., flush=True)`.

**Bug trouvé et corrigé pendant la vérification manuelle, pas anticipé** : un premier `print(...)` sans `flush=True` semblait fonctionner en local (terminal interactif), mais lors du test réel avec la sortie redirigée vers un fichier (`uvicorn ... > fichier.log 2>&1 &`, ce que fait tout déploiement réel), seule la ligne du `logger.warning` apparaissait — le `print` restait bloqué dans le buffer stdout, jamais écrit tant que le process tournait. Corrigé en ajoutant `flush=True`. Sans cette vérification manuelle réelle (le test automatisé utilise `capsys`, qui ne reproduit pas ce problème de bufferisation), ce bug serait passé inaperçu malgré des tests verts.

### Suppression de l'inscription libre-service

- `api/routers/auth.py::inscrire` supprimé (route `/auth/inscription` n'existe plus, confirmé 404 en réel).
- `UtilisateurCreation` (schéma) conservé mais repurposé pour la validation dans le nouveau script, plus consommé par aucun endpoint.
- Nouveau `scripts/creer_utilisateur.py` : `uv run python scripts/creer_utilisateur.py EMAIL MOT_DE_PASSE [ROLE]`, rôle `employe` par défaut (jamais le rôle privilégié sans le demander explicitement), réutilise `UtilisateurCreation` pour la validation et `hacher_mot_de_passe` pour le hachage — vérifié réellement (création, doublon refusé, rôle invalide refusé avec message clair, rôle par défaut confirmé `employe`).
- Flutter : `login_screen.dart` perd son mode inscription (bouton, bascule, rôle codé en dur) ; `auth_provider.dart`/`cubiqq_repository.dart` perdent la méthode `inscrire`.
- Aucun impact sur la suite de tests existante : `api/tests/conftest.py` créait déjà les comptes de test directement via l'ORM, jamais via l'endpoint supprimé.

### Cascade de corbeille (`api/corbeille.py`)

`marquer_cascade_trajet`/`marquer_cascade_mission`/`marquer_cascade_journee` prennent maintenant `(ancien, nouveau)` au lieu d'une seule `valeur` — chaque `UPDATE` (et chaque requête `SELECT` pour la récursion) filtre désormais sur `supprime_le == ancien` : une mise à la corbeille ne cascade qu'aux enfants encore actifs (`ancien=None`), une restauration ne cascade qu'aux enfants supprimés exactement au même instant que le parent (`ancien=`son ancien `supprime_le`, capturé avant de le remettre à `None`). Trois tests de régression ajoutés (un par niveau de la hiérarchie : Journée→Mission, Mission→Trajet, Trajet→Arrêt), chacun vérifiant qu'une ressource supprimée indépendamment avant la suppression du parent reste supprimée après restauration de celui-ci.

### Non corrigé, documenté

Le §4 (purge physique vs. restauration concurrente) reste non corrigé — fenêtre de course trop étroite et improbable (le script est une action manuelle et délibérée, jamais planifiée) pour justifier la complexité d'un verrouillage distribué sur un outil interne à petite équipe. À reconsidérer si une purge planifiée automatique est un jour introduite.

### Vérifié réellement

- `uv run ruff check .`, `uv run mypy`, `uv run pytest --cov=engine --cov=api` : 282 tests (compte à jour après la suppression du mécanisme "bloc estimé", voir [phase 7](phase-7-cycle-vie-blocs.md)), 100 % de couverture, aucune régression sur les phases 1 à 11.
- `flutter analyze` et `flutter test` (18 tests).
- Vérification manuelle réelle via un serveur `uvicorn` réel : démarrage sans `CUBIQQ_JWT_SECRET` → avertissement visible immédiatement dans le fichier de logs (après correction du bug de bufferisation ci-dessus) ; démarrage avec un secret personnalisé → aucun avertissement ; `POST /auth/inscription` → 404 ; `scripts/creer_utilisateur.py` → création réelle, doublon refusé, rôle invalide refusé, rôle par défaut `employe` confirmé (comptes de vérification nettoyés de la base de dev après coup).
- *(Addendum §5)* Root cause confirmée par un test de contrôle : en retirant temporairement `heroTag: null` des 3 écrans de l'`IndexedStack` (Camions/Blocs/Missions), `test/home_shell_test.dart` échoue exactement avec `FlutterError: There are multiple heroes that share the same tag within a subtree` en reproduisant le chemin de navigation réel (bascule sur l'onglet Missions puis tap sur une mission) — confirmant que c'était bien la cause du gel, pas une coïncidence. Remis en place, le test passe. `test/missions_screen_test.dart` complété d'un test similaire ciblant directement `MissionsScreen`→`MissionDetailScreen`. Piège de diagnostic rencontré en cours de route : appeler `AuthProvider.connecter(...)` directement dans un test (pour obtenir un utilisateur avec `peutEditer: true` et donc un FAB visible) fait réellement passer par `FlutterSecureStorage`, qui sous `flutter test` sur macOS tente d'atteindre le vrai trousseau et bloque indéfiniment — corrigé en enregistrant `TestFlutterSecureStoragePlatform` (fourni officiellement par le paquet pour les tests) via `FlutterSecureStoragePlatform.instance` avant de se connecter ; nécessite la dépendance `flutter_secure_storage_platform_interface` ajoutée en `dev_dependencies`.
