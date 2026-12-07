# Phase 19 — Fiches PDF logistiques et logo d'entreprise

**Statut : terminé**

## Objectif

Une fois la composition des blocs fiable ([phase 17](phase-17-produits-et-boites.md)) et la
disponibilité du stock produit prise en compte ([phase 18](phase-18-disponibilite-stock-produit.md)),
générer des documents imprimables pour le terrain, à la demande (pas d'envoi email automatique —
cohérent avec l'absence de brique SMTP actée en [phase 14](phase-14-comptes-employe-a-la-volee.md)) :

1. **Fiche trajet**, destinée à l'employé/intérimaire/prestataire sur le terrain : arrêts dans
   l'ordre du trajet, libellés, camion(s) affecté(s).
2. **Fiche client**, une par arrêt : contenu livré ou enlevé à cet arrêt (produits + quantités,
   dérivés de `Bloc.composition` via `tache_blocs`), une zone de signature ("bonne réception" pour
   un dépôt, "bon enlèvement" pour une récupération), et un champ commentaire libre pour signaler
   un manquement ou une erreur constatée sur place.
3. Un logo d'entreprise, stocké en base, affiché en en-tête de ces deux fiches.

## Décisions actées avec l'utilisateur avant codage

1. **fpdf2** comme librairie de génération PDF — pur Python, aucune dépendance système
   (contrairement à WeasyPrint/Cairo), cohérent avec "pas de sur-architecture".
2. **Un seul logo global** pour toute l'instance Cubiqq (pas de logo par client) — nouvelle
   entité singleton `EntrepriseORM`, stockée en base (`LargeBinary`), pas sur le système de
   fichiers.
3. **Des fiches PDF séparées, pas un document fusionné** : un PDF "fiche trajet" + un PDF "fiche
   client" par arrêt, chacun paginé automatiquement si son contenu déborde (ex. un long tableau
   de produits à vérifier). Le responsable logistique imprime et agrafe lui-même les fiches
   pertinentes — aucune fusion ni assemblage côté serveur.
4. **Logo géré dans l'écran Paramètres existant** (`parametres_screen.dart`), réservé au
   responsable logistique — pas de nouvel écran dédié.

## Périmètre technique

- `api/models.py::EntrepriseORM` : table singleton (`api/entreprise.py::ID_PARAMETRES_ENTREPRISE`),
  `logo` (`LargeBinary`, nullable), `logo_type_mime` (nullable).
- `api/entreprise.py` : `obtenir_ou_creer_entreprise`, partagé par le routeur logo et la
  génération de fiches.
- `api/routers/entreprise.py` : `GET/PUT/DELETE /entreprise/logo` (écriture réservée responsable
  logistique, validation du type MIME **et** de la signature d'octets du fichier, taille
  maximale 2 Mo).
- `api/fiches_pdf.py` : `generer_fiche_trajet`/`generer_fiche_client`, purement fonctions de
  génération (pas de logique métier au-delà de l'agrégation d'affichage) — vit dans `api/` et
  pas `engine/` (voir notes de complétion).
- `GET /trajets/{id}/fiche-trajet.pdf` (`api/routers/trajets.py`),
  `GET /arrets/{id}/fiche-client.pdf` (`api/routers/arrets.py`) — accès en lecture ouvert à tout
  utilisateur authentifié (même principe que les vues SVG de `api/routers/calculs.py`).
- Flutter : section "Logo de l'entreprise" dans `parametres_screen.dart`
  (`image_picker` pour la sélection), actions PDF dans `trajet_detail_screen.dart`
  (`printing` pour le dialogue d'impression/partage natif).

## Tâches

- [x] `EntrepriseORM` + migration + `api/entreprise.py`.
- [x] `api/routers/entreprise.py` (logo) + tests.
- [x] `api/fiches_pdf.py` (génération) + endpoints + tests (vérification réelle du contenu PDF
      via `pypdf`, pas seulement "status 200").
- [x] `mypy --strict`/`ruff check`/suite complète backend.
- [x] Flutter : `ApiClient`/`CubiqqRepository` (bytes authentifiés, upload multipart).
- [x] Section logo dans `parametres_screen.dart`.
- [x] Actions "Fiche trajet"/"Fiche client" dans `trajet_detail_screen.dart`.
- [x] Tests Flutter, `flutter analyze`, `flutter test`, `flutter build web`.

## Critères de validation (Definition of Done)

- Un responsable logistique peut uploader/remplacer/supprimer le logo de l'entreprise ; un
  employé ne peut pas le modifier mais peut le consulter.
- Un fichier dont le contenu ne correspond pas au type annoncé (signature d'octets invalide) est
  rejeté, même si le client ment sur le `Content-Type`.
- Une fiche trajet et une fiche client se génèrent en PDF valide, contiennent réellement les
  données attendues (arrêts, camion, produits/quantités, sections dépôt/récupération distinctes)
  et intègrent le logo configuré, sans jamais fusionner les deux documents.
- Aucune régression sur les phases 1 à 18.

## Notes de complétion

### Backend

- **Vit dans `api/` plutôt que `engine/`** : `Mission`/`Trajet`/`Arret`/`Tache` n'ont jamais eu de
  miroir domaine pur (introduits directement en persistance en phase 6, contrairement à
  `Bloc`/`Camion`) — cohérent avec `api/mission_taches.py`/`api/composition.py`/
  `api/stock_produits.py`, qui opèrent déjà directement sur les objets ORM.
- **Piège fpdf2 rencontré et corrigé** : la police core "Helvetica" ne supporte pas le tiret
  cadratin "—" (`FPDFUnicodeEncodingException` à l'exécution, jamais détecté par mypy/ruff —
  seul un test générant réellement le PDF et vérifiant son contenu l'a révélé). Corrigé en
  utilisant un simple tiret " - " comme séparateur dans tous les textes rendus. Piège à garder en
  tête pour toute future chaîne affichée dans un PDF fpdf2 sans police Unicode embarquée.
- **`fpdf.image()` accepte directement des `bytes`** (pas besoin d'envelopper dans un
  `io.BytesIO`) — simplifie l'intégration du logo stocké tel quel en base.
- **Vérification réelle du contenu PDF** : `pypdf` (dev uniquement) extrait le texte et liste les
  images intégrées dans les tests (`api/tests/test_fiches_pdf.py`) — vérifie que les libellés
  d'arrêt, noms de produits, quantités et le logo apparaissent réellement, pas seulement que la
  requête renvoie un code 200.
- **Vérifié réellement** : migration testée `upgrade`/`downgrade`/`upgrade` sur la base de
  développement réelle ; 356 tests backend verts, `mypy --strict`/`ruff check` sans erreur
  (y compris les annotations de types fournies nativement par `fpdf2`).

### App Flutter

- **`ApiClient.getBytes`/`putMultipart`** ajoutés à côté des méthodes JSON existantes — un
  contenu binaire (PDF, image) ne peut pas passer par le décodage JSON de `_traiter`.
- **`Printing.layoutPdf`** (paquet `printing`) ouvre le dialogue natif d'impression/partage à
  partir des bytes déjà générés côté serveur — pas de rendu PDF côté client.
- **Piège de test rencontré et corrigé (le plus coûteux de cette phase)** : tout test widget qui
  appelle `AuthProvider.connecter(...)` déclenche `ApiClient.definirJeton`, qui écrit le jeton via
  un vrai `FlutterSecureStorage()` — sans mock, cet appel de canal de plateforme **reste bloqué
  indéfiniment** en environnement `flutter test` (jamais d'exception, jamais de timeout, un
  simple silence qui ressemble à une compilation lente ou à un processus figé). Corrigé en
  ajoutant `FlutterSecureStoragePlatform.instance = TestFlutterSecureStoragePlatform({});` en
  tête de chaque test concerné (`parametres_screen_test.dart`) — le même garde-fou existait déjà
  dans `home_shell_test.dart` depuis une phase antérieure mais n'était pas documenté comme un
  piège générique à anticiper, ce qui a coûté un temps de diagnostic disproportionné (plusieurs
  tentatives d'interruption/relance en le prenant à tort pour un problème de compilation des
  nouvelles dépendances `image_picker`/`printing`). **À retenir pour toute phase future** : dès
  qu'un test widget appelle `connecter()` (ou toute méthode qui persiste un jeton), poser cette
  ligne systématiquement, avant même d'écrire le reste du test.
- Effet de bord découvert pendant ce diagnostic : interrompre un `flutter test` en cours
  (`TaskStop`) ne tue pas toujours le processus `flutter_tester` enfant, qui reste orphelin et
  peut fausser le diagnostic d'une invocation suivante (à tuer explicitement,
  `pkill -f flutter_tester`, avant de relancer un test qui semble à nouveau bloqué).
- **Vérifié réellement** : `flutter analyze` (0 issue), `flutter test` (31/32 verts — le seul
  échec, `journees_screen_test.dart`, est un test préexistant sensible à la date système, sans
  rapport avec cette phase), `flutter build web` (compilation réelle réussie).
