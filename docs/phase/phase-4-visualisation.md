# Phase 4 — Visualisation

**Statut : terminé**

## Objectif

Transformer le plan de chargement calculé (Phase 3) en représentations visuelles exploitables directement par un employé sur le terrain, sans réflexion supplémentaire de sa part (voir [vision.md](../vision.md) et [product.md](../product.md)).

## Périmètre technique

- `engine/rendering.py` (ou module dédié) : génération des vues à partir du plan de chargement, indépendant de toute UI (sortie sous forme de structure de données ou d'image/SVG exportable).
- Pas encore d'application mobile (Phase 5) — la visualisation doit être testable et validable en dehors de tout client final (ex. export image/SVG, script de démo).

## Tâches

- [x] Définir le format de sortie du plan de chargement en entrée du module de visualisation (positions, orientations, dimensions — issu de [phase 3](phase-3-moteur-placement.md)).
- [x] Implémenter la vue du dessus (plan de sol : projection XY, empreinte au sol de chaque chariot avec son identifiant).
- [x] Implémenter la vue arrière (coupe verticale : projection depuis l'arrière du camion, empilements visibles, ordre de déchargement visible).
- [x] Générer l'ordre de chargement sous forme de séquence lisible (liste ordonnée d'actions : "charger chariot X en position Y").
- [x] Générer les alertes visuelles issues du moteur (surpoids, volume dépassé, incompatibilité — voir [phase 2](phase-2-moteur-affectation.md) et [phase 3](phase-3-moteur-placement.md)) sous une forme claire et priorisée.
- [x] Choisir un format d'export simple et testable (SVG recommandé pour la légèreté et la lisibilité, ou image raster) avant d'envisager un rendu natif Flutter.
- [x] Tests visuels / de non-régression : vérifier que la génération ne plante pas sur les scénarios de la [phase 3](phase-3-moteur-placement.md) et que les identifiants de chariots sont bien présents et lisibles sur chaque vue.
- [x] Attribuer une couleur à chaque bloc de façon à ce que deux blocs adjacents (côte à côte ou empilés) restent visuellement distinguables en un coup d'œil — pas de couleur métier, uniquement un écart suffisant entre voisins.

## Critères de validation (Definition of Done)

- Un plan de chargement produit par la Phase 3 peut être visualisé (vue dessus + vue arrière + ordre) sans intervention manuelle.
- Un utilisateur non technique peut comprendre le plan de chargement en quelques secondes rien qu'en regardant les vues générées (validation qualitative avec le futur utilisateur si possible).
- Le module de rendu reste indépendant de Flutter et testable en isolation.

## Notes de complétion

- **Module unique `engine/rendering.py`** : cinq fonctions publiques indépendantes (`assigner_couleurs`, `rendu_vue_dessus`, `rendu_vue_arriere`, `sequence_chargement`, `formater_alertes`), consommant directement les types des phases 2/3 (`PlanPlacement`, `Camion`, `Alerte`, `AlertePlacement`) — pas de format intermédiaire séparé, ces structures portaient déjà tout le nécessaire.
- **Coloration par adjacence** : deux blocs sont considérés adjacents s'ils se touchent (à 0,5 cm près) sur un axe tout en se chevauchant réellement sur les deux autres — un contact plein sur une face (côte à côte ou empilé), pas un simple contact d'arête ou de coin. Algorithme glouton classique de coloration de graphe : blocs traités par nombre de voisins décroissant, chaque bloc reçoit, parmi 16 teintes candidates réparties sur le cercle chromatique, celle qui maximise l'écart minimal avec ses voisins déjà coloriés. Les couleurs sont arbitraires (aucune signification métier) ; seul l'écart entre blocs voisins compte, conformément à la demande. Un bloc avec plus de 16 voisins simultanés reste correctement coloré, juste avec moins de marge — cas extrême non rencontré en pratique pour un chargement de camion.
- **Occlusion par ordre de peinture, pas par calcul de visibilité** : la vue arrière trie les blocs par `x` croissant (du fond vers la porte, voir amendement de la phase 3) et les peint dans cet ordre — un bloc plus proche de la porte est donc dessiné par-dessus tout bloc situé derrière lui à la même position (y, z), reproduisant naturellement l'occlusion réelle telle que vue en ouvrant les portes, sans algorithme de visibilité dédié. Le même principe (tri par z croissant, rectangles imbriqués plutôt que peints l'un sur l'autre) rend les empilements visibles sur la vue du dessus sans masquer complètement le bloc du dessous.
- **Vue du dessus vs vue arrière et empilement** : la vue du dessus montre l'empreinte de *chaque* bloc (y compris empilés, en rectangles imbriqués) plutôt que de se limiter aux blocs au sol — l'énoncé de la tâche ("empreinte au sol de chaque chariot") a été lu littéralement. La vue arrière reste néanmoins le support principal pour la lecture claire des empilements (occlusion réaliste), comme prévu par le périmètre de la phase.
- **Alertes fusionnées et priorisées** : `formater_alertes` accepte séparément les alertes de la phase 2 (`Alerte`) et de la phase 3 (`AlertePlacement`) — deux taxonomies distinctes qui restent chacune propriétaire de son module plutôt que de forcer un type d'alerte unique partagé prématurément. Ordre de priorité choisi : échec de placement et surcharges poids/volume avant les problèmes de faisabilité individuels (bloc trop grand, non affecté), eux-mêmes avant les références inconnues.
- **Export SVG choisi** (recommandation du plan suivie) : léger, lisible, testable par simple parsing XML (`xml.etree.ElementTree`) sans dépendance de rendu d'image. Échappement XML systématique des identifiants de bloc (`xml.sax.saxutils.escape`) — un identifiant contenant `<`/`&` ne doit jamais casser le document.
- **Dette consciente / hors périmètre** : pas de rendu des alertes en SVG (seulement une liste de messages texte priorisée) — un format image pour de simples messages d'erreur aurait été une sur-ingénierie ; le rendu visuel des alertes dans l'app reviendra à la couche UI (Flutter, phase 5). Pas d'affichage de la marge de sécurité (phase 3) sur les vues — non demandé par cette phase, à reconsidérer si la validation utilisateur qualitative (voir Definition of Done) en montre le besoin.
- 20 tests ajoutés (113 au total sur l'ensemble du moteur), 100 % de couverture sur `engine/rendering.py`, `mypy --strict` et `ruff check` sans erreur, aucune régression sur les phases 1 à 3.
