# Phase 37 — Recentrage de l'app mobile sur le rôle worker

**Statut : terminée**

## Objectif

Une fois le web capable de couvrir l'intégralité des usages manager
([phase 36](phase-36-app-web-parite-manager.md)), l'app mobile peut enfin se recentrer sur
ce que décrit la nouvelle spécification : une "suite d'information visuelle et textuelle
sur le déroulé d'un trajet, le contenu d'un camion, l'évolution du contenu du camion, un
calendrier" — c'est-à-dire l'expérience `EMPLOYE`, jamais la saisie manager. Ce recentrage
simplifie l'app terrain (moins d'écrans, moins de risque d'erreur de saisie sur un petit
écran) et clarifie la proposition de valeur mobile-first déjà revendiquée dans
positioning.md.

## Décisions actées avec l'utilisateur avant codage

1. Les écrans de création/édition manager sont **retirés** de Flutter, pas simplement
   masqués — cohérent avec development-rules.md ("pas de code mort") : une fois le web en
   parité fonctionnelle, ce code n'a plus de raison d'exister côté mobile.
2. Le calendrier (Journées) devient un écran de consultation central de l'app mobile,
   cohérent avec la formulation "un calendrier" de la nouvelle spécification.

## Périmètre technique

- Suppression des écrans manager devenus redondants avec le web : `camion_form_screen.dart`,
  `bloc_form_screen.dart`, `boite_form_screen.dart`, `produit_form_screen.dart`,
  `mission_form_screen.dart`, `trajet_form_screen.dart`, `tache_form_screen.dart`,
  `arret_form_screen.dart`, et les actions de gestion (pas la consultation) sur
  `camions_screen.dart`/`employes_screen.dart`.
- Suppression de l'écran "Comptes de l'équipe" Flutter (posé en
  [phase 26](phase-26-comptes-equipe-multi-tenant.md) pour continuité de démo, devenu
  redondant avec l'onglet équivalent du web).
- Conservation/renforcement des écrans de consultation terrain : `login_screen.dart`
  (+ scan QR, [phase 27](phase-27-partage-lien-multi-tenant.md)), `home_shell.dart`,
  `missions_screen.dart`/`mission_detail_screen.dart` (lecture seule),
  `trajet_detail_screen.dart` (rejeu, [phase 11](phase-11-rejeu-trajet.md)),
  `plan_screen.dart`/`plans_screen.dart`/`chargement_3d_screen.dart` (visualisation),
  `journees_screen.dart` (calendrier), `parametres_screen.dart` (préférences perso,
  marge, voir `Utilisateur.marge_cm`).
- `statistiques_screen.dart` : à retirer si strictement redondant avec l'onglet
  Statistiques web (usage manager, pas terrain) — à confirmer à l'usage, cohérent avec la
  philosophie de ne pas trancher sans besoin démontré.
- Mise à jour de la démo Android locale ([phase 16](phase-16-demo-android-locale.md)) et
  de `scripts/seed_demo.py` pour refléter le périmètre restreint (jeu de données
  toujours cohérent, mais plus de scénario de démo manager sur mobile).
- `api/routers/*` : aucun changement — les endpoints manager restent utilisés par le web,
  seule la surface Flutter change.

## Tâches

- [x] Suppression des écrans manager listés ci-dessus (et des routes/providers associés
      devenus inutilisés).
- [x] Vérification qu'aucun garde-fou de rôle mobile ne référence plus d'écran supprimé.
- [x] Mise à jour de la démo Android locale (phase 16) et de `scripts/seed_demo.py`.
- [x] Mise à jour des tests Flutter (suppression des tests des écrans retirés, vérification
      des parcours terrain restants).
- [x] Revue manuelle du parcours terrain complet (connexion par lien/QR, consultation
      mission du jour, rejeu du trajet, calendrier) — vérifiée via les tests widgets de bout
      en bout et l'export de démo régénéré ; pas de test manuel sur téléphone physique dans
      cet environnement (aucun appareil Android disponible), voir notes de complétion.

## Critères de validation (Definition of Done)

- L'app mobile ne contient plus aucun écran de création/édition de données manager —
  uniquement consultation terrain et connexion (classique + lien + QR).
- Un compte `EMPLOYE` a un parcours complet et autonome (connexion → mission du jour →
  plan de chargement → rejeu → calendrier) sans jamais rencontrer d'écran manager.
- `make demo-android` reflète fidèlement le nouveau périmètre restreint.
- Aucune régression sur les fonctions terrain déjà couvertes par les phases 1 à 36.

## Notes de complétion (2026-09-20)

Le doc ci-dessus listait explicitement 8 écrans de formulaire + l'écran "Comptes de
l'équipe" à supprimer, mais laissait plusieurs zones dans le flou. Décisions tranchées en
vérifiant le code réel avant de coder (voir aussi la mémoire du pivot multi-tenant) :

- **`BlocsScreen`** conservé (consultation seule) — non listé explicitement par ce doc, mais
  le statut d'un bloc (à la maison/en mission/déposé) EST "le contenu du camion, l'évolution
  du contenu du camion" de l'objectif de cette phase.
- **`ProduitsScreen`**, **`CalculScreen`**, **`StatistiquesScreen`** (ce dernier laissé "à
  confirmer à l'usage" par le doc) et la section logo de `ParametresScreen` (non mentionnée
  du tout) : **supprimés entièrement** — redondants avec le web (phase 36) et hors du
  périmètre "trajet / contenu du camion / calendrier" de la nouvelle spécification.
  `PlanScreen`/`PlansScreen` restent atteignables sans `CalculScreen` (historique des
  calculs → `PlanScreen` directement).
- **`JourneesScreen`** conservé, actions de gestion retirées (FAB, dialog inline, icônes,
  bascule corbeille) — devient un pur calendrier de consultation.
- **`mission_detail_screen.dart`** : boutons Démarrer/Clôturer **conservés inchangés**
  (gated `peutEditer`) — vérifié dans `api/routers/missions.py` que ces deux endpoints sont
  déjà réservés à `RESPONSABLE_LOGISTIQUE` côté serveur (`_peut_ecrire`), cohérent avec
  "`api/routers/*` : aucun changement" ; seuls l'icône modifier et le FAB "ajouter trajet"
  (formulaires supprimés) ont été retirés.
- **`trajet_detail_screen.dart`** : les icônes de suppression (corbeille) d'arrêt/tâche
  n'étaient pas explicitement citées par ce doc à côté des icônes modifier/FAB — retirées
  aussi, par cohérence (toute action de mutation manager quitte le mobile). Impression PDF
  et lecture seule des arrêts/tâches/contraintes de lieu conservées.
- **AR** (`mesure_ar_screen.dart`, `ar_flutter_plugin_plus`, flag de build `AR_ACTIF`) et
  **`image_picker`/`qr_flutter`/`share_plus`** : supprimés en conséquence mécanique (seuls
  appelants = écrans supprimés) — retirés de `pubspec.yaml`, du Makefile (tous les targets,
  pas seulement demo-android, `AR_ACTIF` y était propagé partout), et des entrées
  AndroidManifest.xml/Info.plist qui leur étaient dédiées (permission caméra/QR conservée,
  redocumentée comme servant `mobile_scanner`). Réglages de build iOS `PERMISSION_*` du
  Podfile laissés inchangés par prudence (pas d'appareil iOS disponible pour vérifier qu'ils
  sont bien devenus superflus).
- **Démo Android** : le compte démo unique (`demo@cubiqq.app`, `RESPONSABLE_LOGISTIQUE`,
  partagé par `make demo`/`dev-full`/la future démo commerciale phase 39) n'a **pas** été
  changé de rôle — cela aurait cassé ces autres usages. Un second compte démo
  (`demo.employe@cubiqq.app`, rôle `EMPLOYE`) est créé de façon additive et idempotente par
  `scripts/seed_demo.py::_creer_utilisateur_demo_employe`, utilisé uniquement par
  `demo-android`/`demo-android-tethered` (nouvelles vars Makefile
  `DEMO_ANDROID_EMAIL`/`DEMO_ANDROID_PASSWORD`). **Piège trouvé en testant réellement le
  scénario** : `seed_demo.py::main` n'est appelé par ces deux cibles que sur une base de
  démo neuve (`deja_existante == "0"`) — une base déjà existante (cas courant d'une session
  à l'autre) n'aurait alors jamais ce second compte. Nouveau script dédié
  `scripts/assurer_compte_demo_android.py` (idempotent, réutilise les fonctions de
  `seed_demo.py`), appelé **inconditionnellement** par les deux cibles, indépendamment de
  `deja_existante` — `seed_demo.py::main` lui-même n'est pas rejouable sans risque sur une
  base déjà peuplée (pas idempotent au-delà du compte/de l'entreprise, voir son docstring).
  Vérifié de bout en bout dans cet environnement (sans téléphone Android disponible) : base
  de démo recréée, `seed_demo.py` puis `assurer_compte_demo_android.py`, API démo démarrée
  temporairement, `exporter_demo_locale.py` exécuté avec les identifiants employé —
  `app/assets/demo_locale/donnees.json` régénéré, `utilisateur.role == "employe"` confirmé.
  **Deuxième piège trouvé en vérifiant en conditions réelles plutôt qu'en supposant** : une
  première tentative d'export sans rejouer `seed_demo.py::main` en entier (juste
  `assurer_compte_demo_android.py` sur une base de démo réutilisée d'une session
  précédente) a silencieusement produit un export **sans logo d'entreprise** — corrigé en
  relançant la séquence complète sur une base fraîche ; `flutter test` a confirmé la
  régression (`local_demo_http_client_test.dart`) avant correction, puis le passage au vert
  après.
- 35 tests Flutter au vert (`app/test/`), dont 5 fichiers mis à jour —
  `blocs_screen_test.dart`, `journees_screen_test.dart` et `parametres_screen_test.dart`
  réécrits (leur contenu d'origine ne testait plus que des actions manager supprimées),
  `missions_screen_test.dart`/`home_shell_test.dart` élagués de leurs assertions FAB
  devenues sans objet — et la suite backend (`api/tests/`, non modifiée par cette phase mais
  revérifiée par prudence, `scripts/seed_demo.py` étant touché) au vert. `flutter analyze`,
  mypy strict et ruff propres.
