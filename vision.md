# Vision

## Le problème observé

Lors d'une mission en intérim dans une société de logistique, un problème récurrent a été constaté : l'organisation du chargement de la flotte de camions.

Concrètement :

- Les chariots/palettes à charger ont des dimensions, un volume et un poids variables, ainsi qu'une destination.
- Composer un camion (quoi mettre, dans quel ordre, comment agencer) est une charge mentale importante pour les employés, réalisée "à l'œil" ou sur la base de l'expérience.
- Il n'existe pas d'outil qui transforme ce raisonnement en calcul automatique et en représentation visuelle exploitable directement sur le terrain.

La société dispose déjà d'un système pour identifier/numéroter chaque chariot et savoir lequel doit aller dans quel camion. Ce projet ne remplace pas cette brique : il prend le relai une fois l'affectation chariot → camion connue (ou à définir), pour résoudre le **comment charger**.

## Objectif

Construire un outil qui :

1. Modélise camions et chariots (dimensions, volume, poids, contraintes).
2. Calcule automatiquement un plan de chargement valide et efficace.
3. Restitue ce plan sous une forme visuelle simple : vues de coupe (dessus, arrière), ordre de chargement.

## Priorité

L'outil doit avant tout être **opérationnel et extrêmement simple d'usage pour les employés** sur le terrain — pas un outil de planification complexe réservé à des experts. La simplicité d'usage prime sur la sophistication des fonctionnalités.

## Ce que ce projet n'est pas (pour l'instant)

- Ce n'est pas un outil de gestion de flotte complet (pas de GPS, pas de planning de tournées).
- Ce n'est pas (au début) un outil de reconnaissance visuelle automatique — la mesure par caméra/AR est une évolution future, pas un prérequis.
- Ce n'est pas un système qui remplace la logique existante d'attribution des chariots aux camions.

Voir [product.md](product.md) pour le modèle fonctionnel, [architecture.md](architecture.md) pour la stack technique, [optimization.md](optimization.md) pour le cœur algorithmique, et [roadmap.md](roadmap.md) pour la progression.
