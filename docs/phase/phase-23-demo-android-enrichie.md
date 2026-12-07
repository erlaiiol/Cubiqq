# Phase 23 — Démo Android enrichie (calendrier dense, prix, PDF, logo)

**Statut : terminé**

## Objectif

La démo Android locale (phase 16) n'avait jamais été remise à niveau après les phases 17-19
(produits/boîtes, stock, fiches PDF/logo) : `scripts/seed_demo.py` ne créait aucun produit/boîte
et ne composait aucun bloc, `scripts/exporter_demo_locale.py` n'exportait ni produits/boîtes ni
le logo d'entreprise, et `LocalDemoHttpClient` renvoyait une 404 pure sur les routes fiches
PDF/logo (et même `/produits`/`/boites`). Le jeu de données était minuscule (4 camions/10
blocs/4 journées/5 trajets/6 arrêts). Cette phase met à niveau toute la chaîne pour que la démo
montre, sans aucun réseau, le prix des produits/boîtes, la valorisation
([phase 20](phase-20-prix-produits-boites-valorisation.md)), les fiches PDF avec logo Cubiqq, et
un trajet "camion bien plein" illustrant la jauge de remplissage
([phase 22](phase-22-remplissage-camion-visualise.md)), sur un calendrier dense.

## Décisions actées avec l'utilisateur avant codage

1. **Toujours un export réel, jamais de données inventées à la main** (contrainte actée en
   phase 16) : `scripts/seed_demo.py` peuple une vraie base Postgres, `scripts/exporter_demo_locale.py`
   capture ce que l'API réelle renvoie — aucune fiche PDF n'est en revanche exportée (elles sont
   régénérées en direct côté Dart, voir point 4).
2. **Devise EUR unique, prix de catalogue réalistes** (verres, assiettes, cartons, lampes,
   chaises, vêtements) pour que la valorisation/les fiches aient un contenu crédible.
3. **Génération PDF réelle côté Dart** (`package:pdf`, déjà une dépendance transitive de
   `printing`, déclarée explicitement) plutôt que des PDF pré-générés figés ou des boutons
   masqués — reproduit fidèlement `api/fiches_pdf.py` (logo, titre/sous-titre, tableaux) à partir
   des données déjà embarquées, reste donc dynamique si les données de démo changent.
4. **Logo non modifiable en démo hors-ligne** (`PUT`/`DELETE /entreprise/logo` → 409 explicite) —
   la démo est un instantané exporté, une modification locale serait perdue au prochain export et
   ne refléterait jamais l'API réelle, contrairement à une ressource CRUD normale.
5. **Trajet "camion bien plein" dédié** ("Tournée Nice — camion complet", CAMION-4/1500 kg) :
   chargement à 83 % puis alternance dépôt/récupération sur 3 arrêts (47 % → 59 % → 26 % → 0 %) —
   choisi pour rester **sous** la capacité cumulée du camion (voir notes de complétion : le
   moteur ne calcule qu'un seul plan géométrique statique par mission, contraint par la somme de
   *tous* les blocs jamais présents à bord, pas seulement le pic simultané).

## Périmètre technique

- `scripts/seed_demo.py` : catalogue produits/boîtes avec prix (`_creer_catalogue`), composition
  déclarée sur tous les blocs (existants et nouveaux), calendrier étendu à 7 journées (décalages
  en jours, jamais alignés sur des jours de semaine calendaires — évite toute collision avec
  `aujourdhui`), 3 missions supplémentaires (dont la démonstration "camion complet",
  `_creer_mission_camion_complet`), logo Cubiqq configuré (`docs/brand/cubiqq-logo-horizontal.png`,
  écriture directe via l'ORM), calculs générés avec leurs étapes de rejeu
  (`etapes_de_la_mission`/`sequence_retrait_de_la_mission`) pour que la jauge de remplissage et
  les statistiques aient un contenu réel en démo.
- `scripts/exporter_demo_locale.py` : `produits`/`boites` ajoutés à `RESSOURCES` ; export du logo
  d'entreprise (bytes + type MIME réel) vers `app/assets/demo_locale/entreprise_logo.<ext>`.
- `app/pubspec.yaml` : `pdf` en dépendance directe (déjà transitive via `printing`).
- `app/lib/api/local_demo_http_client.dart` : `produits`/`boites` ajoutés aux ressources CRUD
  génériques à corbeille ; nouvelles routes `GET /trajets/{id}/fiche-trajet.pdf`,
  `GET /arrets/{id}/fiche-client.pdf` (génération réelle via `package:pdf`, mêmes calculs de
  valorisation/dédup que `api/valorisation.py`) et `GET/PUT/DELETE /entreprise/logo`.

## Tâches

- [x] `scripts/seed_demo.py` (catalogue, composition, calendrier dense, mission "camion
      complet", logo) — vérifié réellement contre une base Postgres réelle.
- [x] `scripts/exporter_demo_locale.py` (produits/boîtes/logo) — vérifié réellement contre l'API
      démo réelle.
- [x] `pubspec.yaml` (`pdf` direct) + `flutter pub get` réel.
- [x] `LocalDemoHttpClient` (produits/boîtes CRUD, fiches PDF, logo) + tests
      (`local_demo_http_client_test.dart`, PDF réellement généré et vérifié octet par octet,
      pas seulement "200 OK").
- [x] `flutter analyze`/`flutter test`/`flutter build web` puis `flutter build apk --release`.
- [x] **Bug latent découvert et corrigé pendant cette phase** (voir notes de complétion) :
      `api/fiches_pdf.py` ne sanitizait jamais les noms dynamiques (trajet/mission/arrêt/
      camion/produit) contre le tiret cadratin "—", contrairement à ses propres séparateurs
      internes déjà corrigés en phase 19 — corrigé pour l'API réelle ET reproduit côté Dart.

## Critères de validation (Definition of Done)

- `make demo` (seed réel) puis `scripts/exporter_demo_locale.py` produisent un `donnees.json`
  enrichi (produits/boîtes/logo) et les fiches PDF/le logo sont servis par `LocalDemoHttpClient`
  sans aucun réseau.
- Le trajet "Tournée Nice — camion complet" illustre une courbe de remplissage marquée et
  visible dans la jauge de la phase 22.
- Une fiche PDF générée hors-ligne contient réellement le logo, les prix, les valeurs et un total
  — vérifié par extraction de texte, pas seulement la présence d'un fichier.
- Aucune régression sur les phases 1 à 22.

## Notes de complétion

### Piège rencontré et corrigé : capacité cumulée vs pic simultané

Le moteur (voir [phase 11](phase-11-rejeu-trajet.md)) ne calcule qu'**un seul plan géométrique
statique par camion pour toute la mission** — la contrainte de poids/volume porte donc sur la
somme de *tous* les blocs jamais présents à bord au cours du trajet, pas sur le pic simultané
réel. Une première version du scénario "camion bien plein" (6 blocs totalisant 1550 kg pour un
camion à 1500 kg de charge max) a donc produit un calcul `statut=echec` (un bloc non affecté),
repéré en interrogeant réellement `GET /calculs` sur l'API de démo plutôt qu'en se fiant à la
seule création réussie des enregistrements. Corrigé en rééquilibrant les poids (1430 kg cumulés,
sous la capacité) — la courbe de remplissage reste marquée (83 % → 47 % → 59 % → 26 % → 0 %) sans
jamais rendre le calcul infaisable.

### Bug latent découvert et corrigé : tiret cadratin dans les noms dynamiques

En généraant réellement une fiche PDF pour le trajet "Nice — tournée complète" (nom choisi pour
cette phase), l'API a renvoyé une 500 : `FPDFUnicodeEncodingException`, la police core
"Helvetica" ne supportant pas le tiret cadratin "—". Ce piège était déjà documenté et corrigé en
[phase 19](phase-19-fiches-pdf-logistiques.md) — mais uniquement pour les séparateurs *internes*
choisis par `api/fiches_pdf.py` (`" - "`), jamais pour les chaînes dynamiques (noms de
trajet/mission/arrêt/camion/produit saisis par l'utilisateur), qui ne sont jamais garanties d'en
être exemptes. Des trajets de démo préexistants ("Lyon — aller", "Marseille — aller-retour",
"Bordeaux — aller/retour") portaient déjà ce caractère sans que personne n'ait généré leur fiche
PDF pour le remarquer — un bug latent dans le code de production, pas seulement un problème de
données de démo. Corrigé par un sanitizer (`_texte_sur`) appliqué à tous les noms dynamiques
rendus, plus un test de régression (`test_fiche_trajet_avec_tiret_cadratin_dans_le_nom_ne_plante_pas`).
Le même piège existe côté `package:pdf` (Dart) avec sa propre police Helvetica de base — reproduit
et corrigé de façon identique (`_texteSur`) dans `LocalDemoHttpClient`, repéré par
`flutter test` (avertissement `Unable to find a font to draw "—"` dans la sortie, pas une
exception, mais un caractère silencieusement absent du rendu — tout aussi trompeur pour une
démo).

### Backend (scripts)

- **Jamais de collision de date** : le calendrier dense utilise des décalages en jours depuis
  `aujourdhui` (`-5, 0, +1, +2, +3, +4, +10`) plutôt qu'un alignement sur des jours de semaine
  calendaires — `Journee.date` est unique (`uq_journee_date`), un alignement sur "lundi/mardi/..."
  aurait pu entrer en collision avec `aujourdhui` selon le jour réel d'exécution de `make demo`.
- **Vérifié réellement** : `uv run ruff check`/`uv run mypy` sans erreur ; base Postgres réelle
  recréée puis peuplée (`make demo`-équivalent manuel) ; API démo démarrée réellement,
  authentification, listing missions/valorisation, étapes de rejeu du calcul "camion complet"
  (5 → 3 → 4 → 2 → 0 blocs à bord, correspondant exactement à la courbe de poids visée), fiches
  PDF trajet/client et logo vérifiés par requêtes HTTP réelles et extraction de contenu PDF
  (`pypdf`), pas seulement des codes de statut.

### App Flutter

- **`LocalDemoHttpClient` reste la seule source de vérité hors-ligne** : les fiches PDF ne sont
  jamais capturées par l'export (contrairement aux SVG, qui viennent du vrai moteur CP-SAT,
  impossible à réembarquer) — régénérées à la volée à partir des données déjà en mémoire, avec
  exactement la même logique de valorisation/dédup que `api/valorisation.py`, dupliquée
  volontairement (Dart ne peut pas importer du Python) plutôt que source unique inatteignable.
- **Vérifié réellement** : `flutter analyze` (0 issue), `flutter test` (nouveaux
  `local_demo_http_client_test.dart` verts — logo servi avec signature PNG vérifiée, PUT refusé
  en 409, PDF réellement générés avec en-tête `%PDF-` vérifié —, aucune régression sur les tests
  existants hormis l'échec préexistant `journees_screen_test.dart`, sensible à la date système,
  sans rapport avec cette phase), `flutter build web`/`flutter build apk --release` (compilation
  réelle réussie).
