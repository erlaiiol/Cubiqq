# Phase 8 — AR / caméra

**Statut : codé, désactivé par défaut — non activé en usage réel (voir Notes de complétion)**

## Objectif

Utiliser la caméra du téléphone (et le LiDAR/AR quand disponible) pour estimer les dimensions d'un chariot, réduisant la saisie manuelle. Rappel du principe directeur de [architecture.md](../architecture.md) : **la vision/IA mesure ou identifie, elle ne décide jamais du placement.**

## Périmètre technique

- iOS : ARKit / LiDAR (sur appareils compatibles).
- Android : ARCore.
- Intégration Flutter (plugin natif ou bridge vers le code natif AR).
- Le résultat de la mesure alimente uniquement la création/édition d'un `Chariot` ([phase 1](phase-1-modele-donnees.md)) — jamais le moteur de placement directement.

## Tâches

- [x] Étudier la faisabilité et la précision réaliste de la mesure par caméra/LiDAR sur le parc d'appareils cible (avant tout développement — cette phase a le plus d'incertitude technique du projet). Voir "Notes de faisabilité" ci-dessous.
- [x] Définir le contrat de sortie de la mesure : dimensions estimées + niveau de confiance/marge d'erreur (ne jamais présenter une estimation comme une mesure exacte).
- [x] Implémenter l'intégration ARKit (iOS) pour l'estimation de dimensions.
- [x] Implémenter l'intégration ARCore (Android) pour l'estimation de dimensions.
- [x] Intégrer le flux dans l'app Flutter : capture → estimation → pré-remplissage du formulaire chariot avec possibilité de correction manuelle par l'utilisateur (jamais de saisie automatique non vérifiable).
- [x] Gérer explicitement les cas d'échec de mesure (appareil non compatible, LiDAR absent, éclairage insuffisant) avec repli propre vers la saisie manuelle.
- [ ] Tests sur appareils réels représentatifs (avec et sans LiDAR) — **non fait, aucun matériel disponible au moment du développement (voir Notes de complétion).** Bloquant explicite avant toute activation en usage réel.

## Critères de validation (Definition of Done)

- L'estimation par caméra est toujours présentée comme une aide à la saisie, jamais comme une donnée validée automatiquement. ✅ (voir `MesureAr`, toujours éditable avant enregistrement)
- L'app reste pleinement fonctionnelle sans la fonctionnalité AR (repli vers la saisie manuelle systématique). ✅ (fonctionnalité désactivée par défaut, `AR_ACTIF=false`)
- Tests réalisés sur au moins un appareil iOS avec LiDAR et un appareil Android représentatif du parc cible. ❌ **Non satisfait** — voir Notes de complétion. La fonctionnalité ne doit pas être activée (`AR_ACTIF=true`) en usage réel tant que ce point n'est pas levé.

## Notes de faisabilité

*(recherche documentaire, août 2026)*

### Couverture matérielle iOS (LiDAR)

Seuls les modèles **Pro/Pro Max** ont un scanner LiDAR : iPhone 12 Pro et suivants (13/14/15/16/17 Pro et Pro Max), iPad Pro 11" (2ᵉ gén.+), 12.9" (4ᵉ gén.+) et 13". Les iPhone/iPad non-Pro (y compris tous les iPad Air/mini) n'en ont **aucun**.

**Mise à jour (confirmée avec le client avant l'implémentation)** : le parc réel des employés terrain est **majoritairement composé d'appareils non-Pro/Android** — la mesure LiDAR de haute précision ne sera donc utile qu'à une minorité d'utilisateurs, le repli manuel restant la norme pour la majorité, pas l'exception. Ce constat n'a pas empêché l'implémentation (décision explicite du client, voir Notes de complétion) mais reste déterminant pour la priorité de cette fonctionnalité par rapport au reste du produit.

### Précision réaliste

- **iOS avec LiDAR** : études indépendantes convergent vers 1 à 3 cm de précision typique sous 3 m. Des solutions commerciales de dimensionnement logistique dédiées (ex. vMeasure) annoncent jusqu'à ~0,5 cm en conditions optimales avec capture multi-frames, mais retombent à une tolérance pratique de 2-3 cm sur du fret irrégulier — cohérent avec les études indépendantes.
- **iOS sans LiDAR** (ARKit seul) : pas de capteur de profondeur actif, seulement SLAM visuel + détection de plans. Aucune source fiable trouvée quantifiant une précision de mesure d'objet dans ce mode.
- **Android (ARCore)** : l'API Depth ne nécessite pas de capteur ToF (calcul par mouvement), et plus de 88 % du parc Android actif la supporterait (mai 2026). Mais même sur des appareils *avec* LiDAR/ToF, des études de terrain rapportent 10-20 cm de précision à 95 % de confiance — la simple disponibilité de l'API ne garantit pas une précision exploitable.
- **Conclusion** : Android est le maillon le plus incertain de cette phase en l'état des capteurs grand public, bien plus qu'iOS Pro/LiDAR. Aucun de ces chiffres n'a pu être validé empiriquement dans ce projet (pas de matériel de test) — voir `margeErreurArDefautCm` dans les notes de complétion.

### Écosystème Flutter

Le plugin historique `ar_flutter_plugin` (pub.dev) est à l'abandon (dernière version fin 2022). Le fork communautaire `ar_flutter_plugin_plus` reste maintenu en 2026 et couvre ARKit (iOS) et ARCore (Android) sous une seule API — c'est celui retenu pour l'implémentation (voir Notes de complétion).

### Précédent industriel

Des solutions commerciales dédiées au dimensionnement de colis/palettes existent et fonctionnent en production (vMeasure sur iPhone 15 Pro+/LiDAR, MobileDemand xDIM/xPIM) — la mesure de dimensions par caméra/LiDAR est un problème résolu dans l'industrie. Nuance : ces solutions s'appuient souvent sur du matériel dédié (tablettes durcies, caméra 3D spécifique), pas nécessairement "n'importe quel téléphone".

### Point d'architecture

Le mécanisme de marge de sécurité existant (`MARGE_SECURITE_CM_DEFAUT`/`MARGE_SECURITE_VOLUME_RATIO_DEFAUT`, voir `engine/validation.py` et [phase 1](phase-1-modele-donnees.md)) réduit les dimensions **utiles du camion** — il ne couvre pas l'incertitude sur les dimensions **déclarées d'un bloc**. Résolu par le contrat de mesure (`MesureAr.margeErreurCm`, voir Notes de complétion) : la marge d'erreur est exposée séparément et l'utilisateur doit valider/corriger manuellement les dimensions avant tout enregistrement — jamais de fusion silencieuse avec `marge_cm`.

## Notes de complétion

### Décision de procéder malgré les blocages identifiés

Deux blocages ont été identifiés avant le développement : (1) le parc d'appareils réel des employés est majoritairement non-Pro/Android (précision LiDAR inutile pour la plupart), et (2) **aucun matériel de test réel** (iOS avec LiDAR, Android représentatif) n'était disponible pour valider quoi que ce soit, alors que le DoD de cette phase l'exige explicitement. Face à ce double constat, décision explicite du client : coder l'intégration complète mais la laisser **désactivée par défaut** derrière un drapeau de configuration (`AR_ACTIF`, `false` par défaut), à activer plus tard une fois qu'un test réel sera possible. Le code ci-dessous n'a donc **jamais tourné sur un appareil réel** — toute activation en production doit d'abord repasser par la tâche de test non cochée ci-dessus.

### Choix technique

- **`ar_flutter_plugin_plus` (v1.1.3)** retenu comme unique dépendance AR (couvre ARKit et ARCore sous une seule API Dart) plutôt que d'intégrer `arkit_plugin`/`arcore_flutter_plus` séparément — réduit de moitié la surface de code plateforme-spécifique à écrire à l'aveugle. L'API exacte utilisée (`ARView`, `onARViewCreated`, `ARSessionManager.onInitialize`/`onPlaneOrPointTap`/`getDistanceBetweenVectors`, `ARHitTestResult.worldTransform`) a été vérifiée directement dans le code source du paquet installé (`~/.pub-cache`), pas seulement dans sa documentation — pour éviter d'halluciner une signature de méthode invérifiable autrement.
- **Approche de mesure : "mètre AR" à 3 paires de points tapés** (longueur, largeur, hauteur), plutôt qu'une détection automatique de contour — l'API du paquet expose un test de collision (hit-test) point par point et une fonction de distance entre deux points (`getDistanceBetweenVectors`), pas de détection de bounding-box. C'est l'approche la plus robuste réalisable avec cette API sans pouvoir valider empiriquement une alternative plus automatique.
- **Contrat de mesure** (`lib/models/mesure_ar.dart`) : `MesureAr { longueurCm, largeurCm, hauteurCm, margeErreurCm }`. `margeErreurCm` (`margeErreurArDefautCm = 3.0`) est une **valeur conservative documentée**, pas une mesure empirique de la précision réelle de l'appareil (impossible à établir sans test réel) — dérivée des études indépendantes citées plus haut. *(Correction a posteriori, voir [phase 7](phase-7-cycle-vie-blocs.md) : la mesure caméra ne marque plus automatiquement le bloc comme `estime: true` — ce champ a été entièrement supprimé, un bloc mesuré par caméra reste éditable/vérifiable avant enregistrement comme n'importe quel bloc.)*
- **Drapeau `AR_ACTIF`** (`lib/services/mesure_ar_config.dart`, `bool.fromEnvironment`, défaut `false`) : le bouton "Mesurer avec la caméra" sur `bloc_form_screen.dart` n'existe que si activé. Propagé via `--dart-define` dans toutes les cibles Makefile concernées (`dev`, `prod`, `demo`, `android-bundle`, `ios-bundle`) — `make dev AR_ACTIF=true` pour l'activer une fois un test réel possible.
- **Gestion d'échec** : `ARSessionManager.onInitialize` est encapsulé dans un `try/catch` — tout échec d'initialisation (appareil incompatible) affiche un état d'erreur avec repli explicite vers "Revenir à la saisie manuelle". Les erreurs de session en cours (perte de tracking, etc.) sont déjà affichées automatiquement par le paquet via une snackbar (`ARSessionManager.onError`, interne au paquet).

### Configuration native

- **iOS** : `NSCameraUsageDescription` ajoutée à `Info.plist` (obligatoire dès que le code caméra est présent dans le binaire, même si `AR_ACTIF=false` au runtime) ; réglages `IPHONEOS_DEPLOYMENT_TARGET`/`GCC_PREPROCESSOR_DEFINITIONS` ajoutés au `Podfile` (requis par le paquet, documentés sur sa page pub.dev).
- **Android** : permission `CAMERA` + `<uses-feature android:name="android.hardware.camera.ar" android:required="false">` + `<meta-data android:name="com.google.ar.core" android:value="optional">` — `required="false"`/`"optional"` explicitement pour que l'app reste installable sur un appareil sans ARCore (voir DoD).
- **Piège rencontré et corrigé** : le paquet exige un JDK 17 précis pour son propre toolchain Gradle — sans résolveur de toolchain configuré, Gradle refuse de le télécharger automatiquement même si un JDK 21/25 est déjà installé sur la machine (`Toolchain download repositories have not been configured`). Corrigé en ajoutant le plugin `org.gradle.toolchains.foojay-resolver-convention` (v1.0.0) à `android/settings.gradle.kts`.
- **Limitations connues du paquet, non corrigées (upstream)** : avertissement Flutter sur l'usage de l'ancien Kotlin Gradle Plugin (deviendra une erreur dans une future version de Flutter) ; pas de support Swift Package Manager côté iOS (CocoaPods uniquement) ; bug connu de tracking ARCore sur Android nécessitant `debuggable false` en configuration release (déjà le cas par défaut pour `flutter build appbundle --release`).

### Vérifié réellement (dans les limites de cet environnement, sans matériel AR)

- **`flutter build apk --debug`** : compilation Gradle native complète réussie (après correction du toolchain JDK), y compris le module Android du paquet AR.
- **`flutter build ios --debug --no-codesign`** : compilation Xcode native complète réussie (`pod install` + build), y compris le module iOS du paquet AR.
- **`flutter build web`** : toujours fonctionnel malgré la dépendance native-only (le paquet ne déclare que android/ios, aucune implémentation web — confirmé dans son `pubspec.yaml` — mais le code Dart pur compile sans erreur pour le web).
- **`flutter analyze`/`flutter test`** : sans erreur (12 tests, dont un verrouillant explicitement que le bouton de mesure reste invisible tant que `AR_ACTIF` n'est pas activé).
- **Non vérifié, explicitement hors de portée ici** : tout comportement AR réel (détection de plan, précision de mesure, permissions caméra en conditions réelles, comportement sur appareil sans LiDAR/ARCore) — nécessite un appareil physique, absent de cet environnement.

### Hors périmètre explicite

Recalibrage empirique de `margeErreurArDefautCm` une fois des tests réels possibles. Détection automatique de contour/bounding-box (nécessiterait une API de plus haut niveau que celle disponible dans `ar_flutter_plugin_plus`). Tout déploiement en usage réel tant que la tâche de test sur appareil réel n'est pas cochée.
