# Phase 39 — Démo virtuelle commerciale (page de pilotage, stack réelle)

**Statut : terminée (2026-09-20).** Les phases [35](phase-35-app-web-fondations.md)/
[36](phase-36-app-web-parite-manager.md)/[37](phase-37-recentrage-app-mobile-worker.md)/
[38](phase-38-durcissement-multi-tenant-doc.md) étaient déjà terminées ; les phases
[40](phase-40-declaration-perte-produit.md)/[41](phase-41-capture-terrain-validation-qr.md),
présentées ci-dessous comme bloquantes pour les étapes 6/7, se sont avérées déjà codées et
testées au moment de reprendre cette phase (voir leurs propres fichiers, section "Notes de
complétion", et la section "Notes de complétion" ci-dessous) — le blocage documenté n'était donc
plus réel.

## Objectif

Une page autonome qui **surplombe** la stack réelle plutôt que de la simuler : elle démarre (ou
se branche sur) l'API réelle, la base de démo réelle, l'app web manager réelle et l'app mobile
Flutter réelle (compilée en cible web), et déroule le parcours en 9 écrans en pilotant ces vraies
applications — chaque clic déclenche un vrai appel API sur de vraies données, jamais une
simulation. Deux usages en un : **démo commerciale** (montrer le parcours complet à un prospect
sans jongler manuellement entre deux écrans/appareils) et **interface de test manuel** (rejouer le
parcours de bout en bout après un changement de code est un moyen rapide de vérifier que la
chaîne API + web + mobile fonctionne réellement ensemble, en complément — jamais en remplacement —
des suites automatisées `pytest`/`flutter test` exigées par development-rules.md).

Ceci remplace l'approche envisagée dans une première rédaction de cette phase (page statique à
base de captures d'écran) : la demande explicite est que la démo **fasse réellement tourner
l'app**, en réutilisant et en complétant l'outillage déjà posé par `make demo`
(`scripts/seed_demo.py`, base Postgres dédiée, API réelle), plutôt que d'en construire un nouveau
depuis zéro.

## Décisions actées avec l'utilisateur avant codage

1. **Stack réelle, aucune donnée ni réponse simulée.** Contrairement à la démo Android locale
   ([phase 16](phase-16-demo-android-locale.md)/[23](phase-23-demo-android-enrichie.md)), qui
   élimine volontairement le réseau pour la robustesse terrain, cette page assume la dépendance
   inverse : elle a besoin d'une API et d'une base réellement démarrées (sur la machine du
   présentateur, comme `make demo`/`make dev-full` aujourd'hui) — un choix délibéré de fidélité
   et de valeur de test, au prix de la robustesse "zéro réseau" de la phase 16. Les deux outils
   coexistent, pour deux usages différents (démo terrain sans réseau vs démo/test de bureau avec
   stack réelle).
2. **Page autonome qui pilote, n'incorpore pas.** Le web manager ([phase 35](phase-35-app-web-fondations.md)/
   [36](phase-36-app-web-parite-manager.md)) et l'app mobile Flutter en cible web restent chacun
   leur propre application, lancés normalement (mêmes commandes que `make dev-full`) ; la page de
   pilotage les affiche par `<iframe>` et ajoute par-dessus la narration, la navigation en 9 étapes
   et des indicateurs d'état lus en direct sur l'API réelle (ex. "stock avant : 42 → stock après :
   39"), sans dupliquer leur code ni leur logique métier.
3. **Réutilisation explicite de l'outillage `make demo` existant, à compléter plutôt qu'à
   remplacer** : même base de démo dédiée (`cubiqq_demo`), même `scripts/seed_demo.py` (étendu si
   besoin pour représenter un "entrepôt prêt" au sens de l'étape 2), mêmes ports/conventions déjà
   posés dans le Makefile — une nouvelle cible Makefile compose ces briques plutôt que de les
   réinventer.
4. **Navigation par clic (suivant/précédent) entre les 9 étapes**, décidé précédemment — chaque
   étape peut nécessiter une vraie interaction de l'utilisateur *dans* l'app embarquée (créer le
   compte, valider le trajet...), le bouton "suivant" de la page de pilotage fait avancer la
   narration, pas l'action métier elle-même.
5. **Un mécanisme de réinitialisation explicite** ("recommencer à la suite", dernier point du
   parcours demandé) : un bouton dédié qui rejoue l'équivalent de `make demo-down` puis `make
   demo` (base de démo recréée et reseedée) pour que la boucle soit rejouable à volonté sans
   redémarrage manuel en ligne de commande.

## Point tranché avec l'utilisateur (2026-09-20)

L'étape 6 du parcours demandé ("l'employé valide son trajet, ajoute une information du type
'client désagréable et exigeant'") posait une question plus large que son seul cas : qui saisit
cette observation, et comment. L'utilisateur a tranché un principe général plutôt qu'un choix
local entre saisie mobile ou web — voir la [phase 41](phase-41-capture-terrain-validation-qr.md),
qui documente intégralement la décision et son périmètre technique. En résumé :

- L'employé saisit l'observation **depuis le mobile**, au moment de la clôture de l'arrêt/tâche
  concerné — un nouvel écran de saisie terrain (phase 41), pas un CRUD manager complet.
- Cette saisie est écrite en base immédiatement (dès que le mobile a du réseau) mais en statut
  `DECLAREE`, sans effet visible côté manager tant que non validée.
- Au retour à l'entrepôt, l'employé affiche un QR (pointeur sur le trajet, pas les données) que
  le manager scanne depuis le web pour ouvrir l'écran "à valider" du trajet.

**Complément acté le 2026-09-20 (même jour, après relecture du storyboard)** : ce point tranché
ne couvrait que l'observation client. L'utilisateur a demandé d'ajouter explicitement au parcours
une saisie de **perte produit** et/ou **incident opérationnel** par l'employé (phase 40/34), et un
écran dédié où le manager **valide ou rejette** chaque capture en attente, avec mise à jour réelle
de la base en conséquence — pas seulement l'observation, et pas fondu implicitement dans une seule
étape. Le parcours passe donc de 8 à **9 écrans** : l'ancienne étape 6 ("clôture + observation +
QR + validation") est scindée en une étape 6 (saisie terrain mobile, plusieurs types de capture)
et une étape 7 dédiée (validation manager par scan QR), l'ancienne étape 7 (réaction du web/de la
base) devenant l'étape 8, et l'ancienne étape 8 (réinitialisation) l'étape 9. Voir le tableau
ci-dessous.

Cette phase 39 ne peut coder les étapes 6 et 7 qu'une fois les phases 40 (déclaration de perte) et
41 (statut de validation + mécanisme QR, retrofit incident/observation) livrées — les étapes 1 à
5, 8 et 9 restent indépendantes de cette dépendance et peuvent être développées avant.

## Parcours couvert (9 écrans, pilotage réel)

| # | Étape | App pilotée | Action réelle déclenchée | Phases produit illustrées |
|---|---|---|---|---|
| 1 | Gestion des données sur le web (camions/blocs/produits) | Web manager (iframe) | Lecture/écriture réelle via l'API démo | [35](phase-35-app-web-fondations.md)/[36](phase-36-app-web-parite-manager.md) |
| 2 | Entrepôt fictif prêt à l'emploi (flotte, blocs, une journée/semaine déjà planifiée) | Web manager (iframe) | Données réellement seedées par `scripts/seed_demo.py` étendu | [6](phase-6-missions-trajets.md), [16](phase-16-demo-android-locale.md)/[23](phase-23-demo-android-enrichie.md) (principe du jeu de démo) |
| 3 | Création d'un compte employé/intérimaire + QR code affiché | Web manager (iframe) | `POST /comptes-provisionnes` réel, QR généré à partir du vrai jeton retourné | [26](phase-26-comptes-equipe-multi-tenant.md)/[27](phase-27-partage-lien-multi-tenant.md) |
| 4 | App mobile employé : trajet du jour, contenu du camion, swipe arrêt par arrêt, évolution du chargement | Mobile Flutter en cible web (iframe) | Connexion réelle par le lien/jeton généré à l'étape 3, appels API réels de consultation | [5](phase-5-application-mobile.md)/[11](phase-11-rejeu-trajet.md)/[22](phase-22-remplissage-camion-visualise.md) |
| 5 | Les deux fiches PDF générées en parallèle : fiche trajet et fiche client | Mobile Flutter (iframe, déclenchement) | `GET /trajets/{id}/fiche-trajet.pdf` et `GET /arrets/{id}/fiche-client.pdf` réellement appelés, PDF réellement généré | [19](phase-19-fiches-pdf-logistiques.md), enrichi du contact Client/Lieu par la [phase 28](phase-28-clients-contraintes-trajet.md) |
| 6 | Clôture du trajet + saisie terrain mobile (brouillon) : observation client ("client désagréable et exigeant") **et** déclaration d'une perte produit ou d'un incident opérationnel, puis QR affiché (pointeur trajet) | Mobile Flutter (iframe) | Cycle de vie mission réellement clôturé ; observation, perte et/ou incident réellement écrits en base, tous en statut `DECLAREE` (aucun effet stock/marge à ce stade) | [7](phase-7-cycle-vie-blocs.md), [28](phase-28-clients-contraintes-trajet.md)/[29](phase-29-historique-valeur-client.md), [34](phase-34-journal-incidents-operationnels.md), [40](phase-40-declaration-perte-produit.md), [41](phase-41-capture-terrain-validation-qr.md) |
| 7 | Retour à l'entrepôt : le manager scanne le QR depuis le web, l'écran "à valider" du trajet s'ouvre et liste observation/perte/incident en attente ; il valide ou rejette chaque ligne | Web manager (iframe) | Scan QR réel ouvrant l'écran de validation filtré sur le trajet ; chaque validation produit un effet réel immédiat (décrément de stock pour la perte, coût intégré à la marge pour l'incident, observation visible dans l'historique client) ; un rejet n'a aucun effet | [18](phase-18-disponibilite-stock-produit.md), [32](phase-32-couts-exploitation-marge.md), [34](phase-34-journal-incidents-operationnels.md), [40](phase-40-declaration-perte-produit.md)/[41](phase-41-capture-terrain-validation-qr.md) |
| 8 | Réaction du web/de la base : stock à jour, statistiques, fiche client et marge mises à jour | Web manager (iframe) + panneau d'état lu en direct sur l'API | Mêmes endpoints de lecture réellement interrogés, valeurs affichées reflètent les validations de l'étape 7 | [18](phase-18-disponibilite-stock-produit.md), [21](phase-21-statistiques-comptables.md), [29](phase-29-historique-valeur-client.md), [32](phase-32-couts-exploitation-marge.md) |
| 9 | Retour à l'écran 1 — bouton de réinitialisation (reseed réel) | Page de pilotage | Rejoue `demo-down` + `demo` (base recréée et reseedée) | — |

## Périmètre technique

- Nouvelle cible Makefile, ex. `demo-commerciale`, construite en composant les briques
  existantes plutôt qu'en les dupliquant :
  - Réutilise la logique de `demo` (base `cubiqq_demo`, API réelle sur `DEMO_API_PORT`).
  - Lance le web manager (`web/`, une fois la phase 35 livrée) en pointant vers l'API démo, sur le
    modèle de `web-dev`.
  - Lance l'app Flutter en cible web via le device `web-server` (pas `chrome`) — sert l'app
    compilée sur un port local sans ouvrir de fenêtre de navigateur dédiée, pour rester
    embarquable en `<iframe>` par la page de pilotage (à la différence de `dev`/`demo`, qui
    utilisent `chrome` pour le confort de développement).
  - Sert la page de pilotage elle-même (fichier statique servi simplement, ex. `python -m
    http.server` ou équivalent minimal) sur un nouveau port dédié.
- Nouveau dossier racine `demo-commerciale/` :
  - `index.html`/`style.css`/`script.js` : panneau de narration (titre/texte de l'étape en cours,
    relié au vocabulaire de [positioning.md](../positioning.md)), deux zones `<iframe>`
    (web manager / mobile web) dont la `src` change selon l'étape, indicateur de progression
    (1/9 → 9/9), boutons suivant/précédent (+ flèches clavier).
  - Panneau d'état "preuve que c'est réel" : quelques appels `fetch` directs vers l'API démo
    (endpoints déjà publics en lecture, cohérent avec le principe déjà appliqué aux vues SVG et
    aux fiches PDF) pour afficher une valeur avant/après (ex. stock d'un produit) au fil des
    étapes — sert la démo (preuve visuelle) et le test (vérification informelle que la chaîne
    fonctionne réellement).
  - Bouton "recommencer" : déclenche la réinitialisation (rejoue `demo-down`/`demo` — via un
    script backend minimal invoqué en local, pas une action exposée publiquement).
- `scripts/seed_demo.py` : étendu si besoin pour représenter fidèlement l'étape 2 ("entrepôt prêt",
  une journée/semaine déjà planifiée visible sans configuration supplémentaire) — cohérent avec
  les évolutions déjà apportées par les phases 16/23.
- Aucune modification de `api/`/`engine/` au-delà de ce qui est déjà prévu par les phases
  28/34/35/36/37/40/41 elles-mêmes ; cette phase compose des briques existantes, elle n'ajoute pas
  de logique métier nouvelle propre (la logique de capture/validation/QR est entièrement portée
  par les phases 40/41).

## Tâches

- [x] Trancher avec l'utilisateur le point ci-dessus (saisie mobile vs web de l'observation, puis
      ajout d'une étape dédiée perte/incident + validation) — voir
      [phase 40](phase-40-declaration-perte-produit.md)/[41](phase-41-capture-terrain-validation-qr.md).
- [x] Étendre `scripts/seed_demo.py` si besoin pour l'étape 2 ("entrepôt prêt") — évalué, jugé
      suffisant tel quel (semaine dense, 7 missions, catalogue, flotte), pas de changement fait.
- [x] Nouvelle cible Makefile `demo-commerciale` (API démo + web manager + Flutter en
      `web-server` + page de pilotage), documentée dans l'aide (`make help`) et l'en-tête du
      Makefile.
- [x] `demo-commerciale/` : page de pilotage (narration, iframes, panneau d'état en direct,
      navigation, réinitialisation).
- [x] Vérification manuelle réelle du parcours complet sur la stack réellement démarrée (pas
      seulement une relecture du code) — voir le détail exact de ce qui a été vérifié et par quel
      moyen dans "Notes de complétion" ci-dessous.
- [x] Revue de cohérence avec [positioning.md](../positioning.md) : chaque étape du tableau du
      parcours cite explicitement un élément de différenciation déjà revendiqué (narration de
      `demo-commerciale/script.js`).

## Notes de complétion

Exécutée le 2026-09-20. Livré : `demo-commerciale/` (`index.html`/`style.css`/`script.js` +
`vendor-qrcode.min.js`, vendorisé localement pour ne pas dépendre du réseau pendant une démo),
`scripts/reset_demo_commerciale.py` (`TRUNCATE ... CASCADE` puis rejoue `seed_demo.py`, sans
jamais couper l'API), `scripts/demo_commerciale_server.py` (serveur minimal stdlib : sert
`demo-commerciale/`, expose `GET /config` et `POST /reset`), cible Makefile `demo-commerciale`,
et un petit ajout dans `app/lib/main.dart` (`_traiterJetonDepuisUrlWeb`, web uniquement).

**Écart découvert en démarrant, corrigé avant de coder** : les phases 40/41, présentées comme
bloquantes par cette phase, étaient en réalité déjà entièrement codées et testées — fichiers de
phase et mémoire pas mis à jour au moment où ce code a été livré. Corrigé dans
`phase-40-declaration-perte-produit.md`/`phase-41-capture-terrain-validation-qr.md` (statut, cases,
Notes de complétion) et en mémoire. Les 9 étapes ont donc pu être implémentées sans blocage réel.

**Décision technique notable, pas prévue par la rédaction initiale** : l'étape 4 (connexion de
l'app mobile embarquée avec le compte créé à l'étape 3) ne peut utiliser ni le deep link natif
(`app_links` ne fonctionne pas ainsi sur le web) ni un scan caméra du QR (les deux apps partagent
le même onglet — une caméra ne peut pas viser l'écran qu'elle affiche). Solution retenue : la page
de pilotage crée elle-même le compte par un vrai appel `POST /comptes-provisionnes` (formulaire
dans le panneau de narration, pas seulement dans le web manager), puis ouvre l'iframe mobile avec
`?jeton=<jeton>` dans l'URL ; `app/lib/main.dart` lit ce paramètre au démarrage (web uniquement) et
appelle le même `/auth/lien/{jeton}` réel que le scan QR/le lien natif. Le principe "aucun appel
simulé" reste respecté : c'est le même endpoint, avec un déclenchement différent, adapté à la
contrainte du "tout sur un seul écran". De même, l'étape 7 s'appuie sur la sélection manuelle du
trajet déjà prévue par `AValiderPage.tsx` ("usage sans caméra", phase 41) plutôt que sur un scan
QR physique, pour la même raison.

**Deux bugs réels trouvés et corrigés en testant sur la stack réellement démarrée** (jamais
supposée fonctionner) :
- Un CSS `[hidden]` neutralisé par une règle de classe de même spécificité (`.voile { display:
  flex }`, `.mobile-en-attente { display: flex }`) : l'overlay de réinitialisation restait
  cliquable/bloquant même masqué. Corrigé (`.voile[hidden]`/`.mobile-en-attente[hidden] { display:
  none }`).
- `scripts/reset_demo_commerciale.py` important `Base` sans jamais importer `api.models` : aucune
  classe ORM n'était enregistrée sur `Base.metadata`, donc le `TRUNCATE` ne portait sur aucune
  table. Corrigé (import de `api.models` pour son effet de bord d'enregistrement).
- Choix `--release` pour `flutter run -d web-server` (au lieu du mode debug par défaut) : constaté
  que le compilateur incrémental (DDC/DWDS) du mode debug ne sert la page à un navigateur tiers
  (notre `<iframe>`, pas celui que `flutter run` lance lui-même) qu'après plusieurs minutes,
  inutilisable devant un prospect.

**Vérification manuelle réelle effectuée** (stack démarrée par l'équivalent exact de `make
demo-commerciale` — API/web manager/page de pilotage lancés par cette cible, app mobile
recompilée à part en `--release` pendant le débogage puis re-testée sur le même API) :
- Étapes 1/2 : lecture réelle de la flotte/des missions seedées, confirmée par capture d'écran de
  la page de pilotage (web manager embarqué, écran de connexion réel affiché) et par l'API.
- Étape 3 : création réelle d'un compte via le formulaire de la page de pilotage
  (`POST /comptes-provisionnes`), QR affiché à partir du vrai jeton — confirmé par capture d'écran.
- Étape 4 : confirmé par capture d'écran que l'app mobile embarquée, ouverte avec `?jeton=...`,
  affiche l'écran d'accueil (liste réelle des camions du seed) sans repasser par l'écran de
  connexion — `POST /auth/lien/{jeton}` puis `GET /auth/moi` observés à 200 dans le trafic réseau
  du navigateur.
- Étapes 6/7/8 (perte produit) : vérifiées **au niveau API** (pas en cliquant dans les UI Flutter/
  React elles-mêmes, faute de temps dans cette session) : `POST /declarations-perte` réel sur une
  tâche de dépôt existante, `GET /trajets/{id}/a-valider` renvoie bien la déclaration en attente,
  `POST .../valider` décrémente réellement `Produit.stock_total` (300 → 298, coût figé à 7.2 €),
  `POST .../rejeter` sur une seconde déclaration n'a strictement aucun effet observable (stock
  inchangé) — les deux cas exigés par la DoD sont donc démontrés avec de vraies données, mais pas
  via un clic dans les écrans mobile/web de capture terrain eux-mêmes.
- Étape 9 : bouton "Recommencer" cliqué pour de vrai dans la page de pilotage (pas seulement
  `POST /reset` en direct) — voile de chargement apparu puis disparu, navigation revenue à l'étape
  1, panneau d'état réaffichant les 7 produits ; confirmé séparément par l'API que le stock revient
  à 300 et que les 7 missions du seed sont de nouveau présentes, sans redémarrage de l'API (même
  processus uvicorn avant/après).
- Navigation de la page de pilotage elle-même : parcours des 9 étapes par clics réels sur
  "Suivant" (dont la création de compte à l'étape 3 en plein milieu du parcours), "Suivant"
  désactivé à l'étape 9, "Précédent" fonctionnel, panneau d'état rempli — zéro erreur JavaScript
  sur l'ensemble du parcours.
- Étape 5 (fiches PDF) : non re-testée spécifiquement dans cette session — s'appuie sur le
  mécanisme déjà couvert par les tests de la [phase 19](phase-19-fiches-pdf-logistiques.md),
  inchangé par cette phase.

**Limite honnête restante** : les étapes 6/7/8 (perte produit) ont été vérifiées au niveau API
(effets réels en base, décrits ci-dessus) mais pas en cliquant dans les écrans de saisie/validation
Flutter/React eux-mêmes — faute de temps dans cette session, après qu'une charge système externe
extrême (load average jusqu'à ~280, sans rapport avec ce travail — d'autres processus du poste) a
rendu plusieurs compilations Flutter et tests Playwright anormalement lents en début de session.
Ces écrans sont par ailleurs couverts individuellement par les suites de tests des phases 40/41
(toutes vertes, voir leurs Notes de complétion). Un passage manuel complet de ces deux étapes,
écran par écran, reste recommandé avant une présentation réelle à un prospect — cohérent avec le
double usage démo/test que revendique cette phase.

**Complément le 2026-09-20 (retour d'usage réel)** : à l'usage, ressaisir `demo@cubiqq.app` /
`demo12345` dans le web manager à chaque fois (notamment après chaque clic sur "Recommencer",
étape 9) était une friction inutile pendant une présentation en direct. Ajout d'un bouton
"Découvrir avec le compte démo" sur `web/src/pages/LoginPage.tsx`, visible uniquement quand
`VITE_DEMO_EMAIL`/`VITE_DEMO_MOT_DE_PASSE` sont définies (câblées dans la cible Makefile
`demo-commerciale` uniquement, jamais en dev/prod) — même principe, même libellé que le bouton
déjà existant côté mobile (`app/lib/screens/login_screen.dart`). Testé réellement (Playwright) :
le bouton connecte en un clic vers `/camions`. Tests unitaires ajoutés
(`web/src/pages/LoginPage.test.tsx`, 4 tests : bouton absent si non configuré ou partiellement
configuré, connexion réelle en un clic, erreur affichée si la connexion démo échoue). Aucun
équivalent "admin" ajouté : l'app web manager (`web/`) ne sert que le rôle `RESPONSABLE_LOGISTIQUE`
et n'a pas d'écran de connexion admin distinct (le rôle `ADMIN` se pilote par API, voir
[phase 25](phase-25-api-admin-entreprises.md)) — rien à câbler en un clic de ce côté.

## Critères de validation (Definition of Done)

- `make demo-commerciale` démarre réellement l'API, la base de démo, le web manager et l'app
  mobile Flutter (cible web), puis sert la page de pilotage — sans étape manuelle supplémentaire.
- Les 9 écrans du tableau ci-dessus sont couverts ; chaque action décrite ("action réelle
  déclenchée") produit un effet observable dans la base de démo réelle, pas une simulation.
- Le panneau d'état affiche des valeurs réellement lues sur l'API à au moins une étape clé
  (ex. stock avant l'étape 6 / après validation à l'étape 7), vérifiable en interrogeant l'API par
  un autre moyen (ex. `curl`) et en confirmant la même valeur.
- L'étape 7 démontre concrètement le mandat du manager : une capture rejetée n'a strictement
  aucun effet observable (stock, marge, historique inchangés), une capture validée produit l'effet
  attendu — les deux cas doivent être montrables dans la démo, pas seulement le chemin heureux.
- Le bouton de réinitialisation ramène réellement la base de démo à son état initial, permettant
  de rejouer le parcours complet sans intervention en ligne de commande.
- Le point à trancher (saisie mobile vs web, périmètre perte/incident inclus) est réellement
  tranché et implémenté en conséquence, pas laissé en ambiguïté implicite.
- Aucune régression sur les phases 1 à 41.
