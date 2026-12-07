# Phase 2 — Moteur d'affectation

**Statut : terminé**

## Objectif

À partir d'une liste de chariots et d'une flotte de camions disponibles, déterminer quels chariots vont dans quel camion, en respectant poids/volume/dimensions (contraintes dures globales, avant tout placement géométrique fin — le placement précis est la Phase 3).

## Périmètre technique

- `engine/assignment.py` : logique d'affectation chariots → camions.
- Reste en Python pur, aucune dépendance OR-Tools à ce stade (une heuristique gloutonne suffit ici ; OR-Tools arrive en Phase 3 pour le placement géométrique).
- `engine/tests/` : tests unitaires sur des scénarios d'affectation.

## Tâches

- [x] Définir le contrat d'entrée : liste de `Chariot`, liste de `Camion` disponibles (voir [phase-1](phase-1-modele-donnees.md)).
- [x] Implémenter une vérification de faisabilité globale par camion (somme poids ≤ poids max, somme volume ≤ volume utile) avant tout placement fin.
- [x] Implémenter une heuristique d'affectation simple (ex. first-fit decreasing par volume/poids) pour proposer une répartition initiale chariots → camions.
- [x] Gérer le cas où l'affectation chariot → camion est déjà fournie en entrée (le système existant du client s'en charge parfois — voir [product.md](../product.md)) : dans ce cas, l'affectation devient une étape de **vérification** plutôt que de calcul.
- [x] Détecter et remonter explicitement les cas infaisables (aucun camion ne peut absorber un chariot donné, flotte insuffisante pour le volume total, etc.) sous forme d'alertes structurées (voir sortie attendue dans [product.md](../product.md)).
- [x] Tests sur scénarios : affectation triviale, flotte insuffisante, chariot surdimensionné pour tous les camions disponibles, égalité de charge entre plusieurs camions.
- [x] Une livraison peut nécessiter plusieurs camions : minimiser le nombre de camions effectivement utilisés plutôt que de les remplir dans un ordre arbitraire (voir [docs/optimization.md](../optimization.md)).

## Critères de validation (Definition of Done)

- Le moteur d'affectation fonctionne indépendamment de tout moteur de placement géométrique.
- Toute infaisabilité est détectée et explicitée (pas d'échec silencieux ni de plan invalide retourné comme valide).
- Couverture de tests ≥ 90 % sur `engine/assignment.py`.
- Aucune régression sur les tests de la [phase 1](phase-1-modele-donnees.md).

## Notes de complétion

- Deux points d'entrée distincts dans `engine/assignment.py`, correspondant aux deux modes du flux fonctionnel décrit dans [product.md](../product.md) : `affecter_blocs` (calcul, heuristique first-fit decreasing) et `verifier_affectation` (vérification a posteriori d'une affectation déjà fournie par le client).
- **First-fit decreasing** : tri des blocs par volume décroissant (poids décroissant en cas d'égalité), puis placement dans le premier camion de la liste (ordre fourni par l'appelant) ayant assez de capacité poids/volume *restante* et où le bloc tient dimensionnellement — réutilise `tient_en_dimensions` de la [phase 1](phase-1-modele-donnees.md) plutôt que de dupliquer la logique. L'ordre de la liste de camions et le tri stable de Python rendent le choix déterministe en cas d'égalité de capacité entre plusieurs camions (pas de hasard sur les cas limites).
- **Alertes structurées** : `Alerte` (type `TypeAlerte` + message + `bloc_id`/`camion_id` optionnels) plutôt qu'une simple liste de chaînes, pour rester exploitable par du code appelant (UI, API) sans reparser un message texte. Deux types distincts pour un bloc non placé — `BLOC_TROP_GRAND` (ne tient dans aucun camion de la flotte, même vide) vs `BLOC_NON_AFFECTE` (tiendrait dimensionnellement mais capacité restante insuffisante partout, ex. flotte insuffisante en volume total) — pour permettre à l'utilisateur de distinguer "ce chariot ne rentrera jamais dans cette flotte" de "il faut un camion de plus/mieux réparti".
- `verifier_affectation` remonte les blocs/camions référencés mais inconnus (`BLOC_INCONNU` / `CAMION_INCONNU`) comme alertes plutôt que de lever une exception, pour que l'appelant voie tous les problèmes d'une affectation externe en une seule passe plutôt qu'un seul à la fois. Elle remonte aussi comme `blocs_non_affectes` tout bloc de l'entrée absent de l'affectation fournie, par cohérence avec `affecter_blocs`.
- `ResultatAffectation.faisable` centralise la règle "pas d'échec silencieux" : vrai seulement si aucun bloc non affecté et aucune alerte, pour éviter qu'un appelant oublie de vérifier `alertes` en plus de `blocs_non_affectes`.
- Aucune dépendance à OR-Tools à ce stade, conformément au périmètre de la phase — l'heuristique gloutonne suffit pour la faisabilité globale, le placement géométrique fin reste entièrement du ressort de la [phase 3](phase-3-moteur-placement.md).
- 20 tests ajoutés (54 au total avec les phases précédentes), 100 % de couverture sur `engine/assignment.py`, `mypy --strict` et `ruff check` sans erreur, aucune régression sur les tests des phases 1.

### Amendement : minimisation du nombre de camions et marge de sécurité (post-Phase 3)

- **Minimiser le nombre de camions utilisés** : `affecter_blocs` trie désormais aussi les camions par capacité volume décroissante (poids max décroissant en cas d'égalité) avant d'appliquer le first-fit — pas seulement les blocs. Sans ce tri, l'algorithme aurait rempli les camions dans l'ordre reçu de l'appelant, pouvant entamer inutilement plusieurs petits camions alors qu'un seul grand aurait suffi. Reste une heuristique (pas une recherche exhaustive du sous-ensemble minimal de camions) — cohérent avec le choix initial de rester en Python pur sans OR-Tools à cette phase.
- **`ResultatAffectation.camions_utilises`** (nouvelle propriété) : ensemble des camions effectivement utilisés, dérivé de `affectation`. Expose explicitement la réponse à "combien de camions pour cette livraison ?" plutôt que de laisser chaque appelant recalculer `set(affectation.values())`.
- **Marge de sécurité sur les tailles** : `affecter_blocs` et `verifier_affectation` acceptent désormais `marge_cm`/`marge_volume_ratio` (mêmes défauts que [engine/validation.py](../phase-1-modele-donnees.md)), propagés à `tient_en_dimensions` et à la capacité volume utilisée pour le first-fit. Le poids n'est pas concerné (voir notes de la [phase 1](phase-1-modele-donnees.md)).
- 8 tests ajoutés pour ces deux comportements (93 au total avec les phases précédentes), 100 % de couverture maintenue, `mypy --strict` et `ruff check` sans erreur.
