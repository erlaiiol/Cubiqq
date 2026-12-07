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

## Ambition à moyen terme : accumuler pour optimiser au-delà du chargement

Le moteur actuel (voir [architecture.md](architecture.md)) résout un problème précis : la
géométrie d'un chargement. Mais chaque donnée saisie par un manager — contraintes de
camion/bloc, contraintes de trajet et de client, défauts/qualités/comportements constatés
(voir [phase 28](phase/phase-28-clients-contraintes-trajet.md)) — n'a pas qu'une valeur
immédiate pour la mission en cours : c'est un actif qui s'accumule dans le temps.
L'ambition à moyen terme est que cette donnée accumulée serve un jour à optimiser
**l'ensemble du fonctionnement logistique** d'une entreprise cliente, pas seulement le
placement dans un camion — par exemple anticiper les trajets à risque, ajuster une
tournée selon le comportement connu d'un client, ou repérer des patterns de défauts
récurrents sur une flotte.

Cette ambition n'est **pas** un mandat pour construire cette couche d'optimisation
maintenant — cohérent avec la règle directrice de [roadmap.md](roadmap.md) (ne pas
sur-architecturer, ne pas anticiper sans besoin démontré) et avec le principe déjà acté en
[phase 9](phase/phase-9-optimisations-avancees.md) (ne pas ajuster sans retour d'usage
réel). C'est en revanche un mandat clair sur **comment concevoir chaque nouveau champ de
donnée dès maintenant** : privilégier des attributs structurés, typés et datés plutôt que
du texte libre non exploitable, pour que l'accumulation actuelle reste utilisable plus
tard sans reconception ni ressaisie (voir
[development-rules.md](development-rules.md)).

## Ce que ce projet n'est pas (pour l'instant)

- Ce n'est pas un outil de gestion de flotte complet (pas de GPS, pas de planning de tournées).
- Ce n'est pas un outil de reconnaissance visuelle automatique — la mesure par caméra/AR a été essayée ([phase 8](phase/phase-8-ar-camera.md)) puis entièrement retirée ([phase 37](phase/phase-37-recentrage-app-mobile-worker.md)), faute d'avoir jamais démontré sa valeur en usage réel ; jamais un prérequis du cœur de valeur.
- Ce n'est pas un système qui remplace la logique existante d'attribution des chariots aux camions.

Voir [product.md](product.md) pour le modèle fonctionnel, [architecture.md](architecture.md) pour la stack technique, [optimization.md](optimization.md) pour le cœur algorithmique, et [roadmap.md](roadmap.md) pour la progression.
