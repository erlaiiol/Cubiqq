# Phase 3 — Moteur de placement 2D/3D

**Statut : terminé**

## Objectif

Résoudre le placement géométrique précis des chariots dans le volume du camion : position (x, y, z) et orientation de chaque chariot, en respectant toutes les contraintes dures et en optimisant les contraintes souples. C'est le cœur du 3D Bin Packing Problem décrit dans [optimization.md](../optimization.md).

## Périmètre technique

- `engine/placement.py` : modélisation et résolution du problème de placement.
- Introduction d'OR-Tools / CP-SAT (voir [architecture.md](../architecture.md)) comme solveur de contraintes.
- `engine/tests/` : tests sur des scénarios de placement, y compris scénarios générés/randomisés pour couvrir plus de cas.

## Tâches

- [x] Modéliser le problème pour CP-SAT : variables de position (x, y, z) et d'orientation par chariot, domaine borné par les dimensions intérieures du camion.
- [x] Implémenter les contraintes dures géométriques : non-chevauchement des chariots, respect des dimensions des portes pour l'insertion/sortie, respect de l'orientation autorisée, respect de l'empilabilité et de la charge max supportée en cas d'empilement.
- [x] Implémenter les contraintes dures globales déjà couvertes en [phase 2](phase-2-moteur-affectation.md) comme garde-fou final (poids, volume) — double vérification en sortie de solveur.
- [x] Implémenter la fonction objectif à partir des contraintes souples de [optimization.md](../optimization.md) : remplissage, équilibrage du poids, minimisation des espaces perdus, ordre de déchargement, minimisation des manipulations. Prioriser/pondérer explicitement ces objectifs (documenter les poids choisis).
- [x] Fixer un budget de temps de résolution (timeout) compatible avec un usage opérationnel (secondes) — privilégier une solution correcte rapide à l'optimum global.
- [x] Implémenter une vérification post-solveur systématique de toutes les contraintes dures avant de considérer un plan comme valide (ne jamais faire confiance aveuglément à la sortie du solveur).
- [x] Gérer explicitement le cas "aucune solution trouvée dans le budget de temps" (retour d'alerte structurée, pas de plan partiel présenté comme valide).
- [x] Tests : scénarios simples (quelques chariots, une évidence géométrique), scénarios de charge (nombreux chariots, quasi-saturation du camion), scénarios avec contraintes d'incompatibilité/empilement.

## Critères de validation (Definition of Done)

- Un plan retourné comme "valide" respecte à 100 % les contraintes dures — vérifié par du code, pas seulement par confiance dans le solveur.
- Le temps de résolution reste dans le budget fixé sur les scénarios de test représentatifs.
- Couverture de tests ≥ 85 % sur `engine/placement.py` (tolérance légèrement inférieure aux autres phases compte tenu de la nature combinatoire du code).
- Aucune régression sur les tests des [phase 1](phase-1-modele-donnees.md) et [phase 2](phase-2-moteur-affectation.md).

## Notes de complétion

- **Domaines entiers pour CP-SAT** : dimensions et positions sont arrondies au centimètre entier le plus proche (le solveur exige des domaines entiers) ; les poids au kg entier, mais uniquement pour la contrainte de charge supportée en empilement — les gardes-fous globaux poids/volume restent en float exact (`_poids_et_volume_totaux_ok`), la précision cm/kg étant largement suffisante pour du chargement de camion.
- **Refactor partagé avec la phase 1** : `orientations_possibles(bloc)` a été extrait de `tient_en_dimensions` (dans `engine/validation.py`) pour être réutilisé tel quel par `engine/placement.py` — même règle métier (permutation complète si `orientation_autorisee`, orientation d'origine sinon) exploitée à deux endroits désormais, ce qui justifie l'abstraction (voir development-rules.md).
- **Non-chevauchement 3D** : pas de primitive CP-SAT native pour le no-overlap 3D — modélisé par paire de blocs via 6 littéraux booléens réifiés (séparation possible sur x, y ou z dans un sens ou l'autre) et une contrainte `add_bool_or` exigeant qu'au moins un littéral soit vrai. Complexité O(n²) en nombre de contraintes, acceptable pour le nombre de blocs par camion visé par le produit.
- **Empilement simplifié** : un bloc est soit au sol (z=0), soit empilé exactement sur un seul autre bloc avec une empreinte x/y et des dimensions de base identiques (pas de support partiel ni de support à cheval sur plusieurs blocs). Décision assumée pour rester dans le périmètre de la phase — le cas réel visé (empiler un chariot/une palette sur un autre de même emprise) est couvert ; le support multi-blocs relèverait d'un vrai raffinement géométrique hors scope ici.
- **Contrainte de porte** : modélisée comme `largeur_effective ≤ largeur_porte` et `hauteur_effective ≤ hauteur_porte` sur l'orientation finale de chaque bloc, indépendamment de sa position — hypothèse que le chargement se fait par l'arrière, le long de l'axe longueur (cohérent avec `docs/product.md`).
- **Fonction objectif** (poids documentés en constantes `POIDS_OBJECTIF_*` dans `engine/placement.py`, priorité décroissante) : (1) compacité — minimiser `max(x + longueur)`, proxy à la fois du remplissage et des espaces perdus ; (2) équilibrage avant/arrière ; (3) équilibrage gauche/droite (impact jugé moindre qu'avant/arrière) ; (4) ordre de déchargement, actif seulement si l'appelant fournit `ordre_destinations` (liste des arrêts dans l'ordre de tournée) — sans cet argument, ce terme est nul.
- **Dette consciente / hors périmètre explicite** :
  - *Incompatibilités entre types de marchandises* (citée dans `optimization.md` mais absente de la liste de tâches de cette phase) : non modélisée — `Bloc.contraintes` reste un sac de tags libres, sans politique d'incompatibilité définie dans le contrat de données actuel.
  - *Minimisation des manipulations* (éviter de déplacer un chariot déjà placé) : sans objet pour un solveur qui recalcule un plan à partir de zéro à chaque appel — nécessiterait un état de placement précédent en entrée, non prévu par le contrat actuel. À traiter si une replanification incrémentale est un jour demandée.
  - Le placement raisonne bloc par bloc au sein d'*un seul camion* (les blocs déjà affectés par la [phase 2](phase-2-moteur-affectation.md)) ; il n'y a pas de repli automatique vers un autre camion de la flotte en cas d'échec géométrique — ce niveau d'orchestration reviendrait à la couche appelante (API, phase ultérieure).
- **Revalidation post-solveur** (`_valider_solution_ou_lever`) : relève `PlacementInterneError` (pas une `AlertePlacement`) en cas de violation — une violation à ce stade signale un bug du modèle, pas un cas métier infaisable ; testée directement avec des positions synthétiques pour garantir que chaque vérification détecte réellement ce qu'elle prétend détecter, indépendamment du solveur.
- Nouvelle dépendance runtime `ortools` ajoutée à `pyproject.toml` (jusqu'ici `engine` n'avait aucune dépendance externe) — installée via `uv sync --extra dev`.
- 26 tests ajoutés (81 au total avec les phases précédentes), 100 % de couverture sur `engine/placement.py` (au-delà du seuil de 85 % visé par cette phase), `mypy --strict` et `ruff check` sans erreur, aucune régression sur les phases 1 et 2. Tous les scénarios de test résolvent en moins d'une seconde avec un budget de résolution de 5s.

### Amendement : marge de sécurité sur les tailles

- `placer_blocs` accepte désormais `marge_cm`/`marge_volume_ratio` (mêmes défauts que [engine/validation.py](../phase-1-modele-donnees.md), voir notes de la phase 1). Le camion transmis au solveur CP-SAT (`_ModeleCpSat`) utilise les dimensions/porte réduites (`dimensions_utiles`/`porte_utile`) au lieu des dimensions déclarées brutes.
- La revalidation post-solveur (`_valider_solution_ou_lever`) a été mise à jour pour revalider contre ces **mêmes bornes réduites arrondies au cm**, pas les dimensions brutes du camion — sinon la revalidation aurait été une vérification plus laxiste que ce qui a réellement été imposé au solveur, ce qui aurait pu masquer un bug (ex. une marge mal appliquée dans la construction du modèle).
- Tests ajoutés pour ce comportement dans `engine/tests/test_placement.py` (dont un vérifiant explicitement qu'une position respecte la marge demandée), `engine/tests/test_validation.py` et `engine/tests/test_assignment.py` (mêmes constantes, réutilisées par les trois modules). Plusieurs scénarios de test existants ajustés (`marge_cm=0.0`) car conçus avec un ajustement volontairement exact (0 cm de jeu) — leur but est de tester le non-chevauchement/l'empilement/la saturation, pas la marge elle-même. 93 tests au total sur l'ensemble du moteur, 100 % de couverture maintenue.

### Amendement : correction du sens de chargement ("au fond" en premier)

- **Bug de sémantique corrigé** : `PositionBloc.x_cm = 0` était documenté comme "la porte du camion", alors que l'objectif de compacité (`POIDS_OBJECTIF_COMPACITE`, minimiser `max(x + longueur)`) pousse déjà les blocs à se regrouper vers `x=0` — ce qui correspond en réalité à la pratique de chargement réelle (on pousse toujours au fond en premier, l'espace vide restant côté porte), pas à un regroupement contre la porte. Le calcul de compacité était donc déjà correct ; seule l'étiquette était fausse. Corrigé : `x_cm = 0` est maintenant documenté comme **le fond du camion** (paroi opposée à la porte).
- Deux conséquences concrètes de cette correction, qui elles changent un comportement observable :
  - `_ordre_chargement` triait par `x` décroissant (charger le plus grand x en premier). Avec `x=0` = le fond, charger en premier doit correspondre au `x` le plus **petit** (le plus profond) — tri inversé en `x` croissant.
  - La pondération de `ordre_destinations` poussait les arrêts précoces vers `x` petit ; avec la nouvelle sémantique, ce sont les arrêts **tardifs** qui doivent être poussés vers `x` petit (chargés en premier, donc au fond, pour être déchargés en dernier). Formule simplifiée de `(n_rangs - idx) * x` à `idx * x`.
- Le test `TestOrdreDechargement` a été ajusté en conséquence (inversion de l'assertion sur `x_cm`, renommage). Aucune régression sur le reste de la suite : les tests qui vérifient uniquement l'ordre relatif de chargement (base avant ce qui repose dessus, etc.) restent inchangés car cet ordre relatif ne dépend pas de la convention x=0.
