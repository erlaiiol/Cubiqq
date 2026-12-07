# Phase 27 — Partage du lien de connexion : QR code et partage natif (multi-tenant)

**Statut : terminée — remplace [phase 15](phase-15-partage-lien-connexion.md)**

## Objectif

Reprend à l'identique l'objectif et les décisions de la
[phase 15](phase-15-partage-lien-connexion.md) (QR code affichable/imprimable, partage
natif du téléphone, connexion par scan) sur la base des comptes provisionnés multi-tenant
de la [phase 26](phase-26-comptes-equipe-multi-tenant.md). Aucune décision produit
nouvelle par rapport à la phase 15 : le seul changement est l'entité source du lien
(compte désormais rattaché à une entreprise), invisible du point de vue de la génération
ou du scan du QR.

Cette phase remplace la phase 15 (non codée) ; la phase 15 reste dans l'historique du
dépôt pour tracer les décisions déjà actées.

## Décisions actées avec l'utilisateur avant codage

Reprises intégralement de la phase 15 :

1. **Aucune brique d'envoi d'email côté serveur** — "partager" veut dire ouvrir le partage
   natif du téléphone, l'utilisateur choisit le canal (email/SMS/WhatsApp...).
2. **Le QR code encode exactement le lien** déjà généré en
   [phase 26](phase-26-comptes-equipe-multi-tenant.md) — pas de mécanisme parallèle ;
   réutilisable/réaffichable tant que le compte n'est pas révoqué/expiré.

## Périmètre technique

- Génération du QR (ex. `qr_flutter`) et bouton de partage natif (ex. `share_plus`) : sur
  l'écran de résultat de création d'un compte provisionné et sur le détail d'un compte
  existant — que ces écrans vivent côté Flutter ([phase 26](phase-26-comptes-equipe-multi-tenant.md))
  ou, une fois disponible, côté web ([phase 36](phase-36-app-web-parite-manager.md)) : le
  lien est déjà connu du client dans les deux cas, aucun nouvel appel serveur.
- Web (si [phase 35](phase-35-app-web-fondations.md) déjà en place à ce stade) : génération
  d'un QR affichable/imprimable côté navigateur (ex. bibliothèque JS équivalente à
  `qr_flutter`) — utile pour un manager qui imprime le badge/QR à afficher sur le quai
  plutôt que de le transmettre depuis son téléphone.
- Flutter : option "Se connecter via QR" sur l'écran de connexion (ex. `mobile_scanner`),
  extrait le jeton, appelle `POST /auth/lien/{jeton}` (déjà posé en phase 26).
- Permissions caméra (iOS/Android), dans la continuité de la configuration déjà présente
  pour d'autres usages caméra ([phase 8](phase-8-ar-camera.md)).

## Tâches

- [x] Génération et affichage du QR code (écran de création d'un compte provisionné,
      Flutter — voir "Notes de complétion" pour le détail d'un compte existant).
- [x] Bouton de partage natif (Flutter).
- [x] Écran de connexion Flutter : option de scan QR, extraction du jeton, appel à
      `/auth/lien/{jeton}`.
- [x] Gestion des permissions caméra et des refus de permission.
- [x] Tests (génération du QR à partir d'un lien connu, extraction du jeton depuis un
      contenu scanné valide/invalide).

## Critères de validation (Definition of Done)

- [x] Depuis l'écran de création d'un compte provisionné, le manager peut partager le lien
      via le partage natif ou présenter le QR code — sans quitter l'app ni ressaisir
      d'information.
- [x] Scanner le QR avec l'app mobile connecte directement le compte correspondant, même
      comportement (succès/échec, révoqué/expiré) que la saisie manuelle du lien.
- [x] Un QR invalide, corrompu ou ne correspondant à aucun jeton connu produit un message
      d'erreur clair, jamais un crash ni un état indéterminé.
- [x] Aucune régression sur les phases 1 à 26 (voir "Notes de complétion" — suite de tests
      complète, 55/55, vérifiée avant et après implémentation).

## Notes de complétion (2026-09-17)

- **Écart avec le périmètre technique décrit ci-dessus** : le QR/partage n'est affiché que
  sur l'écran de résultat de création d'un compte provisionné, pas sur un "détail d'un
  compte existant" — ce dernier n'existe pas et **ne peut pas exister** avec l'architecture
  actuelle. `jeton_connexion_hache` (phase 26) est haché en bcrypt à sens unique ; le jeton en
  clair n'est jamais stocké et n'est renvoyé par l'API qu'une seule fois, à la création
  (`POST /comptes-provisionnes`, voir `api/routers/comptes_provisionnes.py`). Aucun endpoint
  ne peut donc redonner le lien en clair pour un compte déjà créé — cohérent avec l'avertissement
  déjà affiché à l'utilisateur ("ne seront plus jamais affichés après la fermeture de cette
  fenêtre"). Web (phase 36) sera soumis à la même contrainte le moment venu.
- Dépendances ajoutées : `qr_flutter` (génération), `share_plus` (partage natif,
  `SharePlus.instance.share(ShareParams(...))`, API du paquet en v13), `mobile_scanner`
  (scan QR). Aucune permission supplémentaire à déclarer : `android.permission.CAMERA` et
  `NSCameraUsageDescription` étaient déjà posés par la phase 8 (AR).
- Logique d'extraction du jeton (`cubiqq://lien/<jeton>` → jeton) factorisée dans
  `lib/utils/lien_connexion.dart` (`extraireJetonDepuisLien`/`extraireJetonDepuisContenuScanne`)
  et réutilisée à la fois par l'interception du deep link (`main.dart::_traiterLien`, déjà
  codée en phase 26) et par le nouvel écran de scan (`scan_connexion_screen.dart`) — pas de
  logique dupliquée, conformément à development-rules.md.
- Écueil de rendu rencontré et corrigé : `QrImageView` utilise un `LayoutBuilder` interne, ce
  qui casse (`LayoutBuilder does not support returning intrinsic dimensions`) une fois placé
  dans le contenu d'un `AlertDialog` (qui calcule les dimensions intrinsèques de son contenu).
  Corrigé en enfermant le QR dans un `Container` à largeur/hauteur **fixes** (contrainte tight,
  court-circuite le calcul intrinsèque avant qu'il n'atteigne le `LayoutBuilder`).
- Écran de scan (`ScanConnexionScreen`) non couvert par un test widget — même limite déjà
  actée pour la mesure par caméra de la phase 8 (aucun test widget non plus) : `MobileScanner`
  déclenche des appels de canal de plateforme réels dès `initState`, non mockables simplement
  en test widget. Seule la logique pure (extraction du jeton) est testée automatiquement ;
  `qr_flutter` dans le dialogue de création est lui testé en widget (rendu du `QrImageView`
  sans crash + présence du bouton de partage). Le comportement caméra réel (scan, permission
  refusée) reste à vérifier manuellement sur un appareil avant mise à disposition — même
  réserve déjà actée pour le deep link de la phase 26 (pas d'émulateur/simulateur disponible
  dans l'environnement de dev).
- Corrigé au passage (préexistant, sans lien avec cette phase) : `test/journees_screen_test.dart`
  utilisait une date de suppression codée en dur (`2026-08-20`) pour vérifier l'affichage
  "Expire dans N jour(s)" (fenêtre de 7 jours avant purge définitive, voir
  `journees_screen.dart`) — devenu faux une fois cette fenêtre dépassée par l'avancement du
  calendrier. Remplacé par une date calculée relativement à `DateTime.now()` à l'exécution du
  test.
