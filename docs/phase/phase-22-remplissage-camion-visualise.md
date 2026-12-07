# Phase 22 — Remplissage camion visualisé arrêt par arrêt

**Statut : terminé**

## Objectif

Le rejeu arrêt par arrêt ([phase 11](phase-11-rejeu-trajet.md)) montre déjà quels blocs sont à
bord à chaque étape, mais uniquement via les vues 2D/3D — sans indication chiffrée de la charge
réelle du camion (poids/volume) à cet instant du trajet. Cette phase ajoute une jauge de
remplissage à côté du sélecteur d'étape existant, pour visualiser concrètement un camion qui se
vide et se remplit au fil d'une tournée.

## Décisions actées avec l'utilisateur avant codage

1. **Entièrement côté Flutter, aucun changement backend.** `EtapeChargement.blocsABord` (les
   ids de blocs à bord à chaque étape) est déjà exposé par l'API depuis la phase 11 ; les blocs
   eux-mêmes (poids/volume) sont déjà chargés ailleurs dans l'app (`BlocsProvider`). Le ratio se
   calcule donc entièrement en mémoire, sans aucun appel réseau supplémentaire.
2. **Repli sur les dimensions brutes** quand `volumeM3`/`volumeUtileM3` n'est pas renseigné —
   même formule que `LocalDemoHttpClient._volumeCamion`/`_volumeBloc` (démo Android locale, voir
   [phase 16](phase-16-demo-android-locale.md)), pour rester cohérent avec la démo hors-ligne.
3. **Jamais plafonné à 100 %** : un ratio au-dessus de 1.0 (surcharge) reste affiché tel quel
   (coloré en rouge), seule la barre visuelle elle-même est plafonnée — jamais un résultat
   silencieusement tronqué qui masquerait un dépassement réel.

## Périmètre technique

- **Nouveau `app/lib/utils/remplissage.dart`** : `TauxRemplissage` (poids/volume à bord + poids
  max/volume utile du camion, `ratioPoids`/`ratioVolume` calculés) et
  `calculerTauxRemplissage(etape, blocsParId, camion)` — fonction pure, testable indépendamment
  de l'UI.
- `plan_screen.dart` : charge désormais aussi `BlocsProvider` (`initState`, comme les autres
  écrans) ; nouvelle jauge (`_jaugeRemplissage`/`_barreRemplissage`) affichée sous le sélecteur
  d'étape existant, deux barres (poids, volume), couleur graduée vert (< 85 %) → orange
  (85-100 %) → rouge (> 100 %), même esthétique que le conteneur arrondi déjà utilisé pour le
  sélecteur d'étape/le sélecteur de vue.

## Tâches

- [x] `app/lib/utils/remplissage.dart` + tests (`remplissage_test.dart` : somme, bloc absent,
      repli sur dimensions brutes, surcharge non plafonnée).
- [x] Intégration dans `plan_screen.dart` (chargement des blocs, jauge sous le sélecteur
      d'étape).
- [x] Extension de `plan_screen_test.dart` (valeurs de jauge vérifiées à deux étapes
      consécutives, calcul manuel confirmé par le test).
- [x] `flutter analyze`/`flutter test`/`flutter build web`.

## Critères de validation (Definition of Done)

- Sur un calcul rattaché à une mission à plusieurs arrêts, la jauge de remplissage (poids et
  volume) change visiblement en naviguant d'étape en étape, reflétant les dépôts/récupérations
  réels.
- Une surcharge (ratio > 100 %) reste visible et n'est jamais masquée.
- Aucune régression sur les phases 1 à 21.

## Notes de complétion

- **Piège de test découvert** : `PlanScreen` ne charge lui-même que les blocs — les camions
  sont supposés déjà chargés par l'écran précédent dans l'app réelle (`CamionsScreen`, premier
  onglet). Les tests existants ne peuplaient jamais `CamionsProvider` (le bouton "Voir en 3D"
  restait silencieusement inopérant, sans que cela casse aucune assertion) — la nouvelle jauge
  a rendu cette lacune visible (aucun `camion` trouvé ⇒ jauge jamais affichée) : corrigé en
  peuplant `CamionsProvider` manuellement dans le test avant `pumpWidget`, plutôt qu'en ajoutant
  un chargement automatique superflu dans `PlanScreen` (qui dupliquerait un appel déjà fait par
  l'écran précédent dans le flux réel).
- Comme `BlocsProvider` n'était auparavant jamais requis par `PlanScreen`, tous les tests
  utilisant un `MockClient` générique (répondant le même SVG à toute requête) ont dû apprendre à
  distinguer `/blocs`/`/camions` du reste — sinon `jsonDecode` échoue sur le corps SVG et
  l'exception, non couverte par `on ApiException`/`on ErreurReseau`, remonte non gérée.
- **Vérifié réellement** : `flutter analyze` (0 issue), `flutter test` (nouveaux
  `remplissage_test.dart` et extensions de `plan_screen_test.dart` verts, valeurs de jauge
  calculées à la main puis confirmées par le test plutôt qu'un simple "le widget existe"),
  `flutter build web` (compilation réelle réussie).
