# Phase 11 — Rejeu du trajet, explication du placement, anti-manutention

**Statut : terminé**

## Objectif

Le plan de chargement calculé (phases 3/4) est aujourd'hui une photo unique et statique : une seule position par bloc, affichée telle quelle en 2D et en 3D, sans lien visible avec les arrêts de la mission. Cette phase ajoute trois choses, demandées ensemble parce qu'elles se répondent :

1. **Rejeu arrêt par arrêt** : pouvoir "swiper" dans les vues 2D et 3D pour voir quels blocs sont encore à bord à chaque étape du trajet (dépôts/récupérations), pas seulement l'état de départ.
2. **Explication du placement** : pouvoir comprendre pourquoi l'app a positionné tel bloc à tel endroit (rang de destination, poids, essieu concerné...).
3. **Limiter les manutentions en cours de route** : éviter, autant que possible, qu'un bloc doive être déplacé pour en libérer l'accès à un arrêt intermédiaire — un transpalette ne manœuvre pas facilement dans un chargement complet. Reste une préférence, jamais un blocage : "si c'est nécessaire, on le fait tout de même" (décision actée avec l'utilisateur).

## Décisions actées avec l'utilisateur avant codage

1. **Anti-manutention : préférence souple, jamais bloquante.** Comme les essieux en [phase 9](phase-9-optimisations-avancees.md) : un terme d'objectif qui pousse le solveur à éviter les inversions d'accessibilité quand c'est possible, plus un avertissement non bloquant (`AvertissementPlacement`) quand un déplacement reste malgré tout nécessaire dans le plan retenu.
2. **Explication du placement : texte généré a posteriori**, pas une vraie traçabilité interne du solveur (CP-SAT n'en fournit pas nativement) — une phrase courte et honnête reconstruite à partir de ce qu'on sait déjà du bloc (rang de destination, poids relatif, essieu concerné, dépassement éventuel).
3. **Rejeu sur les deux vues**, 2D (coupe SVG) et 3D (WebView CSS actuelle, voir phase 4).

## Limite assumée (à documenter, pas à cacher)

Le moteur calcule aujourd'hui **un seul plan géométrique statique** par camion pour toute la mission (tous les blocs jamais présents à bord sur l'ensemble du trajet, positions fixes) — pas un repackaging dynamique à chaque arrêt. Le rejeu par arrêt ne fait donc **pas bouger les blocs entre les étapes** : il filtre, pour chaque arrêt, quels blocs (parmi les positions déjà calculées) sont encore à bord, en s'appuyant sur le lien réel bloc→tâche→arrêt (`tache_blocs`, voir [phase 6](phase-6-missions-trajets.md)) plutôt que sur l'appariement textuel fragile actuel (`Bloc.destination` comparé à une liste de libellés). De même, l'anti-manutention reste une préférence heuristique sur ce plan statique unique (détecter et pénaliser les inversions d'accessibilité), pas une garantie de faisabilité temporelle complète (qui demanderait un modèle de repackaging séquentiel, hors périmètre ici — à envisager dans une phase dédiée si le besoin se confirme à l'usage réel).

Conséquence pratique : cette phase ne concerne que les **calculs rattachés à une mission** (`CalculORM.mission_id` non nul, donc avec des `Trajet`/`Arret` réels à parcourir) — un calcul ad hoc (camions/blocs saisis à la main, sans mission) n'a pas d'arrêts à rejouer et garde l'affichage statique actuel.

## Périmètre technique

- `api/mission_taches.py` ou nouveau module : dérivation d'une séquence structurée par arrêt (`Arret.rang` ordonné) — pour chaque arrêt, les blocs déposés (`TypeTache.DEPOT`) et récupérés (`TypeTache.RECUPERATION`), via `tache_blocs` plutôt qu'un texte.
- `api/routers/calculs.py::_deriver_depuis_mission` : reste responsable de `bloc_ids`/`camion_ids`/`ordre_destinations`, mais le calcul de `ordre_destinations` (et la nouvelle séquence par arrêt) doit s'appuyer sur cette dérivation structurée plutôt que sur `Bloc.destination`.
- `engine/placement.py` : le terme d'objectif "ordre de déchargement" actuel (`POIDS_OBJECTIF_ORDRE_DECHARGEMENT`, basé sur `bloc.destination`) est remplacé/étendu par un terme basé sur la séquence structurée ; nouveau terme de préférence anti-manutention (détecter une inversion d'accessibilité et la pénaliser) ; nouvel avertissement non bloquant si une inversion subsiste dans le plan retenu.
- `api/engine_adapters.py` : exposer, dans `resultat.plans[camion_id]`, la séquence par arrêt (quels blocs sont à bord à chaque étape) et le texte d'explication par bloc.
- Flutter : navigation "swipe" (gauche/droite) sur `plan_screen.dart` (2D) et `chargement_3d_screen.dart` (3D) pour parcourir les arrêts ; affichage du texte d'explication au tap sur un bloc.

## Tâches

- [x] Dérivation structurée bloc→tâche→arrêt (remplace l'appariement textuel `Bloc.destination` pour les calculs dérivés d'une mission).
- [x] Terme d'objectif anti-manutention (préférence souple) + avertissement non bloquant si une inversion subsiste.
- [x] Génération du texte d'explication par bloc (profondeur/rang de retrait, empilement — voir notes ci-dessous pour la portée réelle retenue).
- [x] Exposition API de la séquence par arrêt et des textes d'explication.
- [x] Rejeu arrêt par arrêt en Flutter, vue 2D (coupe SVG).
- [x] Rejeu arrêt par arrêt en Flutter, vue 3D (WebView CSS).
- [x] Affichage du texte d'explication au tap sur un bloc (3D) / en liste (2D, voir notes).
- [x] Tests de non-régression complets (aucune régression sur les phases 1 à 10).

## Critères de validation (Definition of Done)

- Sur un calcul rattaché à une mission à plusieurs arrêts, l'utilisateur peut naviguer (swipe) d'un arrêt à l'autre et voir les blocs déposés disparaître / récupérés apparaître, en 2D comme en 3D.
- Un tap sur un bloc affiche une explication textuelle courte et honnête de son positionnement.
- Le moteur préfère les arrangements sans manutention intermédiaire quand c'est géométriquement possible, sans jamais rendre un plan infaisable pour cette seule raison — un avertissement non bloquant signale les cas où une manutention reste nécessaire.
- Un calcul ad hoc (sans mission) continue de fonctionner exactement comme avant (affichage statique, pas de rejeu).
- Aucune régression sur les phases 1 à 10.

## Notes de complétion

### Dérivation des étapes (`api/mission_taches.py`)

`EtapeChargement` (`libelle`, `arret_id`, `blocs_a_bord`) et `etapes_de_la_mission`/`sequence_retrait_de_la_mission`, construites en réutilisant `taches_actives_de_la_mission` (aucune nouvelle traversée dupliquée) — groupement des tâches consécutives par `arret_id` (`itertools.groupby`), simulation cumulative des dépôts/récupérations/chargements/déchargements. `sequence_retrait_de_la_mission` dérive simplement la différence d'ensembles entre étapes consécutives, pas une seconde traversée.

**Corrections faites pendant l'implémentation, pas anticipées dans le plan initial :**
- Une tâche de chargement ne référence pas toujours explicitement ses blocs en pratique (confirmé par l'usage réel de la fixture de test existante `_construire_mission_avec_taches`, en place depuis la phase 6) — un bloc est donc considéré à bord dès le départ sauf si sa toute première apparition dans les tâches de la mission est une récupération.
- Une étape **"Départ"** est toujours émise en premier, reflétant cet état initial avant tout arrêt — sans elle, un bloc déjà à bord et déposé dès le tout premier arrêt (aucune tâche de chargement explicite avant, cas réel rencontré en vérification manuelle) n'apparaissait dans **aucune** étape du rejeu, silencieusement absent du swipe.
- L'explication textuelle (`engine/rendering.py::expliquer_positions`) ignore les groupes de retrait vides (l'étape "Départ" elle-même, ou un déchargement sans blocs restants) dans son décompte "Nᵉ groupe sur M" — sans ce filtre, un bloc pouvait être présenté comme "2ᵉ groupe sur 3" alors qu'un seul groupe retirait effectivement des blocs. Repéré et corrigé pendant la vérification manuelle réelle (voir plus bas), pas par les tests automatisés initiaux.

### Moteur (`engine/placement.py`)

- `placer_blocs`/`_ModeleCpSat` gagnent `sequence_retrait: list[frozenset[str]] | None`, distinct et prioritaire sur `ordre_destinations` (texte, mode ad hoc conservé tel quel). Le score de profondeur existant (`idx * x[i]`) est factorisé dans `_score_profondeur_par_rang`, partagé par les deux sources — bloc-id exact pour `sequence_retrait` (nouveau poids `POIDS_OBJECTIF_ANTI_MANUTENTION = 2`), texte pour `ordre_destinations` (poids `POIDS_OBJECTIF_ORDRE_DECHARGEMENT = 1` inchangé, donnée moins fiable).
- `_avertissements_manutention` (nouveau, même esprit que `_avertissements_essieux` en phase 9) : détecte deux inversions géométriques sur les positions finales — latérale (même couloir y/z, le bloc retiré plus tard est plus proche de la porte) et verticale (empilement, le bloc du dessus retiré après celui du dessous). Un avertissement par bloc bloqué (le premier bloqueur trouvé), jamais une contrainte.
- `TypeAvertissementPlacement.MANUTENTION_INTERMEDIAIRE_REQUISE` ajouté à côté de `ESSIEU_CHARGE_ELEVEE`.

### API (`api/routers/calculs.py`, `api/engine_adapters.py`)

- `_deriver_depuis_mission` ne construit plus `ordre_destinations` (texte) — elle retourne les `EtapeChargement` de la mission, dont `sequence_retrait` est dérivée dans le routeur. Si l'appelant fournit explicitement `ordre_destinations` pour un calcul par ailleurs rattaché à une mission, celui-ci reste respecté (mode texte), `sequence_retrait` est alors désactivée pour ne pas le court-circuiter silencieusement (le moteur priorise `sequence_retrait` s'il est fourni).
- `construire_resultat_calcul` gagne `sequence_retrait`/`etapes` optionnels ; `plans[camion_id]` gagne `"etapes"` (filtrées aux blocs réellement présents dans ce plan) et `"explications"`.
- `vue-dessus.svg`/`vue-arriere.svg` gagnent un paramètre de requête optionnel `etape: int | None` (`_filtrer_par_etape`) — filtre `positions`/`ordre_chargement`/`couleurs` aux blocs à bord à cette étape avant le rendu SVG ; 404 si l'étape est hors limites ; comportement inchangé si absent.
- **Complétion d'un oubli de la phase 9** repéré en touchant ces mêmes fichiers : `avertissements` (essieux) n'avait jamais été exposé côté Flutter (`PlanCamion` n'avait pas le champ) — corrigé dans cette phase (voir ci-dessous), les avertissements essieux sont maintenant visibles dans l'app, pas seulement dans la réponse API.

### Flutter

- `PlanCamion` gagne `avertissements`, `etapes` (nouvelle classe `EtapeChargement`), `explications` — tous à défaut vide pour la rétrocompatibilité.
- `plan_screen.dart` : sélecteur d'étape (flèches + libellé + "N / M") au-dessus de l'image, navigable aussi par un vrai geste de swipe (`GestureDetector.onHorizontalDragEnd`, seuil de vitesse pour éviter un déclenchement accidentel) ; les URLs SVG portent l'étape courante ; nouvelle section "Pourquoi ce placement ?" (liste, un `ListTile` par bloc — pas de tap direct sur l'image SVG, `flutter_svg` ne permet pas nativement le hit-test par élément) ; nouvelle section "Avertissements" (complète l'oubli de la phase 9) ; le bouton "Voir en 3D" transmet l'étape courante.
- `chargement_3d_screen.dart` : `etapeIndex` optionnel filtre les blocs rendus (entièrement côté client, les positions complètes étant déjà dans `plan` — pas de nouvel appel réseau) ; flèches dans l'AppBar pour changer d'étape ; tap sur un bloc via un `JavaScriptChannel` (`ChargementExplication`) — implémenté en détectant un tap (peu de mouvement depuis `pointerdown`) puis `document.elementFromPoint` plutôt qu'un `onclick` par cuboïde, car `stage.setPointerCapture` redirige `e.target` vers `stage` et empêcherait un `click` natif sur l'élément réellement touché.

### Vérifié réellement

- `uv run ruff check .`, `uv run mypy`, `uv run pytest --cov=engine --cov=api` : 281 tests, 100 % de couverture, aucune régression sur les phases 1 à 10.
- `flutter analyze` et `flutter test` (15 tests, dont l'extension de `plan_screen_test.dart` couvrant le sélecteur d'étape, les explications et les avertissements).
- Vérification manuelle réelle via un serveur `uvicorn` réel et des appels `curl` sur la base de dev : mission à un arrêt portant à la fois un dépôt et une récupération, sans tâche de chargement explicite avant — c'est cette vérification qui a révélé le bug de l'étape "Départ" manquante (bloc déposé invisible dans toutes les étapes) et celui du décompte "Nᵉ groupe" faussé par les groupes vides, tous deux corrigés puis reconfirmés : `GET .../vue-dessus.svg?etape=0` affiche uniquement le bloc déposé, `?etape=1` uniquement le bloc récupéré, `?etape=99` renvoie 404, `resultat.plans[camion_id].etapes`/`.explications` cohérents avec les tâches réelles.
