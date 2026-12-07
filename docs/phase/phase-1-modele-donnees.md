# Phase 1 — Modèle de données

**Statut : terminé**

## Objectif

Poser les structures de données fondamentales du domaine (`Camion`, `Bloc`) et leurs règles de validation de base, en Python pur, sans dépendance externe (pas d'API, pas de DB, pas d'UI). Voir [architecture.md](../architecture.md) pour le principe de découplage.

`Bloc` est le nom générique de toute unité de charge à transporter : un chariot à 4 roues tournantes, un chariot à 2 roues seulement, une palette (déplacée via transpalette), ou un bloc porté manuellement (ni roues ni palette, ex. une pile de chaises). Ces quatre cas partagent la même structure de données ; seul leur `type_mobilite` diffère.

## Périmètre technique

- `engine/models.py` : dataclasses `Camion` et `Bloc`.
- `engine/validation.py` : vérification des contraintes dures de base (voir [optimization.md](../optimization.md)).
- `engine/tests/` : tests unitaires (pytest).
- Aucune persistance, aucune API, aucune UI.

## Tâches

- [x] Définir `Bloc` : id, `type_mobilite` (enum : `chariot_4_roues` / `chariot_2_roues` / `palette`), dimensions (L, l, h), volume (calculé ou fourni), poids, destination, orientation autorisée (bool), empilable (bool + charge max supportée), `fixation_contenu` (enum : `filme` / `sangle` / `stable_sans_fixation` — comment le contenu du bloc est maintenu en place), contraintes particulières (liste de flags/tags).
- [x] Définir `Camion` : dimensions intérieures (L, l, h), volume utile, poids maximum, dimensions des portes, contraintes d'essieux (structure minimale, complétée en Phase 9), autres contraintes (liste de flags/tags).
- [x] Valider les invariants à la construction (dimensions > 0, poids ≥ 0, etc.) — lever une exception explicite si invalide plutôt que d'accepter un objet incohérent.
- [x] Implémenter le calcul de volume à partir des dimensions (si non fourni explicitement).
- [x] Écrire les vérifications de contraintes dures unitaires : un bloc tient-il dans un camion en dimensions (en tenant compte de `orientation_autorisee`) ? en volume ? en poids ?
- [x] Couvrir les cas limites en tests : bloc trop grand, poids négatif, dimensions nulles, camion sans contrainte, etc.
- [x] Documenter chaque classe/fonction publique avec des docstrings claires (types, unités utilisées — préciser explicitement cm/m, kg).

## Critères de validation (Definition of Done)

- Les modèles sont utilisables en Python pur, importables sans aucune dépendance à FastAPI/PostgreSQL/Flutter.
- Couverture de tests ≥ 90 % sur `engine/models.py` et `engine/validation.py`.
- Aucune contrainte dure de [optimization.md](../optimization.md) relative aux dimensions/volume/poids n'est laissée non testée.
- `mypy`/type checking strict passe sans erreur (voir [development-rules.md](../development-rules.md)).

## Notes de complétion

- **Renommage `Chariot` → `Bloc`** : décidé pendant la phase, car le domaine couvre en réalité trois types d'unités de charge (chariot 4 roues tournantes, chariot 2 roues, palette déplacée via transpalette) qui partagent une seule et même structure de données. `Bloc` est le nom générique ; `type_mobilite` (enum `TypeMobilite`) distingue les trois cas. Le champ `orientation_autorisee` reste indépendant du type (pas dérivé automatiquement) — un cas réel pourrait contredire la règle générale.
- **Ajout de `fixation_contenu`** (enum `FixationContenu` : `filme` / `sangle` / `stable_sans_fixation`), non prévu dans le plan initial — capture comment le contenu d'un bloc est maintenu en place pendant le transport. Champ dédié plutôt qu'un tag libre dans `contraintes`, pour rester exploitable par du code (futures contraintes de stabilité).
- `Camion.contraintes_essieux` ajouté comme structure minimale vide (tuple de tags), sans logique de validation — la logique réelle (charge par essieu) est du ressort de la [phase 9](phase-9-optimisations-avancees.md).
- `tient_en_dimensions` gère la permutation des 3 axes uniquement quand `orientation_autorisee` est vrai ; sinon les dimensions du bloc doivent tenir telles quelles sur les axes du camion — traduit directement la contrainte dure « un chariot non rotable ne doit pas être pivoté » de [optimization.md](../optimization.md).
- Dette consciente : les contraintes dures « dimensions des portes » et « essieux » de [optimization.md](../optimization.md) ne sont pas encore vérifiées par du code (seulement stockées comme données sur `Camion`) — hors périmètre explicite de cette phase, à couvrir en phase 3 (portes, lors du placement réel) et phase 9 (essieux).
- **Ajout de `TypeMobilite.PORTE_MANUELLEMENT`** (post-Phase 2) : un quatrième cas sans roues ni palette, transporté à la main (ex. une pile de chaises empilées). Simple valeur d'enum supplémentaire — `type_mobilite` est un champ descriptif qui ne conditionne aucune branche de `engine/validation.py` ni `engine/assignment.py`, donc aucun autre changement de code n'était nécessaire.
- **Empilement (`empilable` / `charge_max_supportee_kg`)** (post-Phase 3, clarification) : ces champs, présents dès la Phase 1, couvrent exactement le besoin "certains blocs permettent de poser quelque chose au-dessus, d'autres non" — indépendamment de la hauteur du bloc. C'est le moteur de placement ([phase 3](phase-3-moteur-placement.md)) qui les exploite pour décider quels blocs peuvent servir de support ; aucun champ supplémentaire n'était nécessaire.
- **Marge de sécurité sur les tailles** (post-Phase 3) : la réalité terrain (mesures approximatives, tolérances) est toujours un peu moins favorable que les chiffres théoriques saisis. Choix : ne **pas** ajouter de champ de marge sur `Bloc`/`Camion` (l'utilisateur ne doit avoir à saisir que les dimensions réelles, voir [product.md](../product.md)) — la marge est une politique du moteur, pas une donnée métier. Implémentée dans `engine/validation.py` comme des constantes par défaut (`MARGE_SECURITE_CM_DEFAUT = 2.0`, `MARGE_SECURITE_VOLUME_RATIO_DEFAUT = 0.97`) et des fonctions pures (`dimensions_utiles`, `porte_utile`, `volume_utile_avec_marge`) qui réduisent la capacité utilisable du camion ; jamais appliquée au poids (`tient_en_poids` reste sans marge, limite réglementaire/sécurité stricte). Réutilisées telles quelles par `engine/assignment.py` et `engine/placement.py` (voir leurs notes de complétion respectives) — un seul point de vérité pour cette politique.
- Stack : Python 3.12, gestion d'environnement via `uv`, lint `ruff`, `mypy --strict`, tests `pytest` + `pytest-cov`. 40 tests à la clôture initiale de la phase, 48 après l'amendement marge de sécurité, 100 % de couverture sur `engine/models.py` et `engine/validation.py`, `mypy --strict` et `ruff check` sans erreur.
