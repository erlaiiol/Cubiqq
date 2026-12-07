# Phase 9 — Optimisations avancées

**Statut : partiellement terminé** — les parties actionnables sans retour d'usage réel sont codées et vérifiées ; la réévaluation des poids de l'objectif et les benchmarks sur flotte réelle restent reportés (voir "Notes de complétion").

## Objectif

Affiner le moteur de placement ([phase 3](phase-3-moteur-placement.md)) avec des contraintes logistiques et réglementaires plus fines, une fois le noyau de base éprouvé en usage réel (post [phase 5](phase-5-application-mobile.md)).

## Périmètre technique

- Extension de `engine/placement.py` (contraintes supplémentaires dans le modèle CP-SAT).
- Pas de nouvelle brique d'architecture — cette phase enrichit le moteur existant.

## Tâches

- [x] Charge maximale par essieu : modéliser la répartition du poids le long de l'axe longitudinal du camion. **Décision actée avec l'utilisateur, contraire à la formulation initiale de cette tâche** : jamais une contrainte dure — une préférence d'optimisation et un avertissement informatif non bloquant (voir "Notes de complétion").
- [x] Centre de gravité : contraindre ou optimiser la position du centre de gravité global du chargement — implémenté comme préférence d'optimisation (terme d'objectif), jamais une contrainte bloquante.
- [x] Contraintes de déchargement multi-arrêts : généraliser l'ordre de déchargement à des tournées avec plusieurs destinations/arrêts — **déjà satisfait par le code existant**, voir "Notes de complétion" (aucun nouveau code moteur nécessaire, seulement des tests de non-régression explicites).
- [ ] Réévaluer les poids de la fonction objectif (remplissage / équilibrage / manipulations / déchargement) à la lumière du retour d'usage réel collecté depuis la [phase 5](phase-5-application-mobile.md). **Reporté** : aucun usage client réel n'existe encore à ce jour.
- [ ] Benchmarks de performance sur des flottes/volumes représentatifs de l'usage réel du client, avec ajustement du budget de temps de résolution si nécessaire. **Reporté**, même raison.
- [x] Tests de non-régression complets sur l'ensemble des scénarios des phases précédentes.

## Critères de validation (Definition of Done)

- ~~Les nouvelles contraintes réglementaires (essieux) sont vérifiées avec la même rigueur que les contraintes dures existantes — aucune tolérance.~~ **Corrigé avec l'utilisateur avant codage** : ce critère contredisait une exigence produit explicite (voir "Notes de complétion"). Remplacé par : la charge par essieu et le centre de gravité restent des préférences d'optimisation et des avertissements informatifs, **jamais des contraintes bloquantes** — l'autonomie de jugement de la personne sur le terrain prime sur le modèle théorique simplifié.
- Les ajustements sont justifiés par des retours d'usage réel documentés, pas par anticipation théorique — d'où le report explicite des deux tâches concernées.
- Aucune régression sur les phases 1 à 8.

## Notes de complétion

### Décision produit actée avant codage : jamais de blocage

Un premier brouillon de plan proposait de traiter la charge par essieu comme une contrainte dure ("aucune tolérance"), conformément à la formulation initiale de cette tâche. L'utilisateur a explicitement rejeté cette approche : la réalité terrain est toujours plus souple qu'un modèle mathématique simplifié, et les travailleurs de la logistique ne doivent jamais sentir que l'app leur impose une rigidité qui brime leur autonomie — l'app simplifie certains axes du chargement/déchargement progressif, elle ne remplace pas le jugement humain sur le terrain. Traitement retenu à la place :
- **Terme d'objectif souple** : le solveur préfère les arrangements qui respectent les essieux déclarés, sans jamais rendre un plan infaisable pour cette seule raison.
- **Avertissement non bloquant** : si le plan retenu dépasse malgré tout une charge déclarée, un message informatif l'indique (`AvertissementPlacement`, distinct des alertes qui elles rendent un plan infaisable) — à charge de la personne sur le terrain d'en juger.

### Modèle par essieux

`engine.models.Essieu` (position le long de l'axe longitudinal + charge max déclarée) : nombre variable par camion, couvre un porteur (2 essieux) comme une semi-remorque (3+). Le camion est découpé en zones délimitées par les points milieu entre essieux consécutifs, et le poids d'un bloc est affecté à la zone où tombe son centre — évite de modéliser une poutre à appuis multiples (statiquement indéterminée dès 3 essieux, sans données réelles pour la calibrer). Approximation assumée : elle ne peut que surestimer la charge de l'essieu le plus proche, jamais la sous-estimer.

### Centre de gravité réel

Les anciens termes booléens `avant`/`arrière`/`gauche`/`droite` (approximation grossière posée en phase 3) sont remplacés par un vrai barycentre pondéré, comparé à sa cible (le centre géométrique du camion) — le poids total des blocs étant une constante connue avant résolution (le moteur place toujours tous les blocs ou renvoie une alerte, jamais un sous-ensemble partiel), pas besoin de variable de division dans le modèle CP-SAT pour le calculer.

### Bug détecté et corrigé pendant la vérification manuelle : échelle des termes d'objectif

Une première implémentation comparait directement le numérateur pondéré (poids × cm, donc en kg·cm) à sa cible, sans le ramener à une échelle en cm. Testé manuellement via un serveur réel : un unique bloc de 900kg dans un camion de 1000cm se retrouvait positionné vers x≈449 (centré) au lieu de x=0 (le fond, seul optimum de compacité pour un bloc seul) — l'écart de centre de gravité, en kg·cm, dominait complètement la compacité (en cm) dès que les poids en jeu dépassaient quelques dizaines de kg, inversant de fait l'ordre de priorité documenté (compacité=10 > centre de gravité=3/2 > essieux=2 > ordre de déchargement=1) quels que soient les poids relatifs choisis. Le même problème affectait le terme essieux (exprimé en kg). Corrigé en ramenant les deux termes à une échelle en cm via `CpModel.add_division_equality` par une **constante** (le poids total des blocs pour le centre de gravité, le poids max déclaré du camion pour les essieux — jamais une division par une variable) avant pondération. Deux tests de régression dédiés (`TestPrioriteObjectif`) verrouillent ce comportement : un bloc très lourd doit rester poussé au fond malgré un centre de gravité ou un essieu qui « préférerait » le centrer.

### Ordre de déchargement multi-arrêts : déjà satisfait

Vérifié avant codage puis confirmé par test : `engine/placement.py::_definir_objectif` bouclait déjà sur un nombre arbitraire de destinations distinctes (pas seulement 2), et `api/routers/calculs.py::_deriver_depuis_mission` (posé en [phase 6](phase-6-missions-trajets.md)) dérive déjà `ordre_destinations` depuis les `Trajet`/`Arret` persistés, dans l'ordre des rangs, avec dédoublonnage des arrêts consécutifs identiques. Aucun nouveau code moteur n'a donc été nécessaire — seulement deux tests de non-régression explicites qui n'existaient pas encore (un scénario moteur à 3 destinations, un scénario API à une mission à 2 trajets/2 arrêts distincts), pour couvrir explicitement ce que le code faisait déjà.

### Champ essieux exposé dans l'app

Sur demande explicite de l'utilisateur, le champ `essieux` (contrairement aux champs `contraintes`/`contraintes_essieux` texte libre, jamais exposés dans le formulaire camion depuis la phase 1) est accessible dans `camion_form_screen.dart` : section "ESSIEUX (OPTIONNEL)" avec légende explicite ("n'empêche jamais la création d'un plan"), lignes ajoutables/supprimables, aucune validation ne bloque une soumission sans essieu.

### Tâches reportées : réévaluation des poids et benchmarks réels

Ces deux tâches sont explicitement conditionnées par le DoD lui-même à un retour d'usage réel ("pas par anticipation théorique") qui n'existe pas encore — aucun client n'utilise l'app en conditions réelles à ce jour. Décision actée avec l'utilisateur : les reporter plutôt que de les fabriquer (même logique que la phase 8 AR, honnête plutôt qu'inventé). À reprendre une fois un usage réel disponible.

### Vérifié réellement

- `uv run ruff check .`, `uv run mypy` (config projet) et `uv run pytest --cov=engine --cov=api` (259 tests, 100 % de couverture) au vert, y compris tous les tests existants des phases 1 à 8 (aucune régression).
- Migration `essieux` (colonne JSONB sur `camions`, `server_default='[]'`) vérifiée avec un cycle réel `upgrade head` / `downgrade -1` / `upgrade head` sur la base de dev.
- Vérification manuelle réelle via un serveur `uvicorn` réel et des appels `curl` : création d'un camion avec essieux via `POST /camions` (round-trip confirmé), calcul avec un bloc dépassant un essieu isolé → `statut: "succes"` avec un avertissement explicite dans `resultat.plans[camion_id].avertissements`, jamais `"echec"`. C'est cette vérification manuelle qui a révélé puis permis de corriger le bug d'échelle des termes d'objectif décrit ci-dessus (non détecté par les tests automatisés initiaux, qui ne comparaient les termes qu'entre eux à poids comparables).
- `flutter analyze` et `flutter test` (14 tests, dont le nouveau `camion_form_screen_test.dart`) au vert.
