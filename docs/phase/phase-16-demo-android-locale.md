# Phase 16 — Démo Android locale (hors-ligne)

**Statut : terminé**

## Objectif

`make demo-android` (variante tethered, voir historique de cette phase) installait un vrai
package sur un téléphone Android relié en USB, mais restait dépendant d'une API tournant sur le
Mac (`adb reverse`) — retour d'usage réel pendant une démo terrain : "impossible de joindre le
serveur" dès que le câble bouge ou que le Mac s'endort. Cette phase élimine cette dépendance :
les données de démo (flotte, blocs, missions, calculs déjà réalisés, vues 2D) sont **embarquées
dans l'apk**, et l'app installée n'a plus besoin d'aucun réseau pour fonctionner — utilisable
debout, dans un entrepôt, déconnectée du Mac.

## Décisions actées avant codage

1. **Intercepter le client HTTP plutôt que dupliquer la couche métier.** `CubiqqRepository`
   accepte déjà un `http.Client` injectable (`ApiClient(httpClient: ...)`, prévu pour les tests).
   Un faux client (`LocalDemoHttpClient`) qui reproduit les mêmes réponses JSON/SVG que l'API
   réelle permet de réutiliser 100 % du code des écrans/providers sans le moindre `if hors-ligne`
   dispersé dans l'app — un seul point d'injection (`main.dart`).
2. **Les données/vues embarquées sont un vrai export de l'API réelle, jamais réimplémentées.**
   `scripts/exporter_demo_locale.py` capture les réponses JSON et les SVG en appelant l'API de
   démo réellement démarrée (mêmes routes que l'app), plutôt que de resérialiser à la main —
   élimine tout risque de divergence de format avec le backend.
3. **Un calcul sur des données créées en direct pendant la démo ne peut pas appeler le vrai
   moteur CP-SAT** (impossible à embarquer sur téléphone). Un moteur de démonstration très
   simplifié (glouton, tri par volume) prend le relais dans ce seul cas, et porte toujours un
   avertissement explicite (`avertissements`) pour ne jamais laisser croire qu'il s'agit du vrai
   moteur — cohérent avec le principe déjà acté en phase 9 (jamais de résultat inventé présenté
   comme fiable).
4. **La planification automatique ([phase 13](phase-13-planification-automatique.md)) reste
   indisponible hors-ligne** plutôt que d'être imitée : son bouton est masqué en mode local
   (`mission_form_screen.dart`) plutôt que de mener à une erreur pendant la démo — construire le
   trajet manuellement puis lancer un calcul reste possible et fonctionne normalement.

## Périmètre technique

- `scripts/exporter_demo_locale.py` : se connecte à l'API de démo réelle, exporte
  `camions/blocs/journees/employes/missions/trajets/arrets/taches/calculs` en JSON
  (`app/assets/demo_locale/donnees.json`) et les vues SVG de chaque calcul/camion/étape
  (`app/assets/demo_locale/svg/`).
- `app/lib/api/local_demo_http_client.dart` : `http.BaseClient` factice — CRUD générique pour
  les 7 ressources à corbeille (`supprime_le`/`restaurer`), cas particulier des camions
  (suppression définitive, pas de corbeille), cycle de vie mission (`demarrer`/`cloturer`
  répliquant `api/routers/missions.py`), calculs (réutilise un calcul déjà exporté si la flotte/
  les blocs correspondent exactement, sinon moteur de démonstration local), vues SVG servies
  depuis les assets bundlés.
- `app/lib/main.dart` : `--dart-define=MODE_LOCAL=true` bascule `ApiClient` sur
  `LocalDemoHttpClient` au lieu d'un vrai `http.Client`.
- `app/lib/screens/mission_form_screen.dart` : bouton de planification automatique masqué en
  mode local.
- `app/pubspec.yaml` : `assets/demo_locale/` embarqué dans le build (placeholder vide committé
  pour que les autres cibles Flutter — `dev`/`prod`/`demo`/`android-bundle`/`ios-bundle` — ne
  dépendent jamais de cet export).
- Makefile : `demo-android` régénère l'export puis compile/installe l'apk (données embarquées,
  aucun réseau requis ensuite) ; l'ancienne approche est conservée sous
  `demo-android-tethered` (secours, ex. tester un vrai calcul CP-SAT sur le téléphone).

## Tâches

- [x] `scripts/exporter_demo_locale.py`.
- [x] `LocalDemoHttpClient` (CRUD générique, camions, cycle de vie mission, calculs, SVG).
- [x] Moteur de démonstration local (heuristique glouton) pour un calcul sur données créées en
      direct, avec avertissement explicite.
- [x] Câblage `main.dart` (`MODE_LOCAL`) + masquage de la planification automatique hors-ligne.
- [x] `pubspec.yaml` (assets + placeholder committé).
- [x] Makefile (`demo-android` réécrite, `demo-android-tethered` en secours).

## Critères de validation (Definition of Done)

- L'app installée via `make demo-android` fonctionne intégralement sans wifi ni câble une fois
  lancée : connexion (compte démo), navigation dans toutes les listes, consultation d'un plan
  déjà calculé (vues 2D réelles + 3D + explication du placement), création/modification/
  suppression d'un bloc/camion/mission en direct.
- Un calcul lancé sur des données seedées retrouve exactement le plan/les vues 2D déjà exportés
  (pas de recalcul silencieux qui diverge du vrai résultat).
- Un calcul lancé sur des données créées en direct produit un plan cohérent (pas de blocs qui se
  chevauchent, respect du poids/volume déclaré) et porte l'avertissement "calcul de
  démonstration hors-ligne".
- `flutter build apk`/`flutter analyze`/`flutter test` restent fonctionnels sans avoir jamais
  lancé l'export (placeholder committé).
- Aucune régression sur les phases 1 à 15.

## Vérifié réellement

- `flutter analyze` : aucun problème.
- `make demo-android` exécuté réellement (base de démo existante réutilisée, 4 camions/10 blocs/
  4 journées/5 employés/4 missions/5 trajets/6 arrêts/13 tâches/2 calculs/4 SVG exportés), apk
  compilé (75,2 Mo) et installé sur un téléphone Android réel via `adb`.
- Vérification manuelle réelle sur l'appareil (captures d'écran + `adb shell input`, wifi et
  API du Mac coupés pendant le test) : écran de connexion → bouton "compte démo" → liste des 4
  camions réels → détail d'un calcul réel (vue 2D SVG correcte, ordre de chargement, explication
  du placement) → création d'un nouveau bloc (`BLOC-DEMO-TEST`, Paris, 100×80×90 cm, 50 kg)
  apparaissant immédiatement dans la liste → suppression (mise à la corbeille) confirmée par la
  boîte de dialogue habituelle. Aucun crash, `adb logcat` propre.
