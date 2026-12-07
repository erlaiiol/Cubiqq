# Optimisation

Ce document est central : c'est lui qui définit ce que le moteur doit réellement garantir. À ne pas négliger ni simplifier à la légère.

## Nature du problème

> Le problème est assimilable à un **3D Bin Packing Problem avec contraintes logistiques**.

On ne cherche pas nécessairement « la solution mathématiquement parfaite », mais **une solution réalisable, sûre et suffisamment bonne rapidement** (temps de calcul compatible avec un usage opérationnel — secondes, pas minutes).

## Contraintes dures (non négociables)

Un plan de chargement qui viole une de ces contraintes est **invalide**, point final :

- dimensions (le chariot doit physiquement tenir dans l'espace alloué) ;
- volume (somme des volumes ≤ volume utile du camion) ;
- poids maximal (somme des poids ≤ poids max autorisé du camion) ;
- dimensions des portes (un chariot doit pouvoir être inséré/sorti par l'ouverture) ;
- contraintes d'orientation (un chariot non rotable ne doit pas être pivoté) ;
- incompatibilités (ex : ne pas mélanger certains types de marchandises).

## Contraintes souples (objectifs à optimiser, arbitrables)

Un plan peut être valide mais plus ou moins "bon" selon :

- maximiser le remplissage (volume/surface utilisée) ;
- centrer le centre de gravité du chargement (barycentre pondéré, longitudinal et transversal — voir [phase 9](phase/phase-9-optimisations-avancees.md)) ;
- respecter, à titre indicatif, la charge maximale déclarée par essieu (voir [phase 9](phase/phase-9-optimisations-avancees.md)) : une préférence d'optimisation et un avertissement informatif sur le plan retenu, **jamais une contrainte bloquante** — la réalité terrain reste toujours plus souple qu'un modèle théorique simplifié, et l'app ne doit jamais priver la personne sur le terrain de son autonomie de jugement ;
- minimiser les espaces perdus ;
- respecter l'ordre de déchargement (dernier chargé = premier déchargé, selon l'itinéraire) — pour un calcul dérivé d'une mission, dérivé bloc par bloc depuis les vraies tâches de dépôt (voir [phase 11](phase/phase-11-rejeu-trajet.md)), pas seulement un texte approximatif ;
- minimiser les manipulations (éviter de devoir déplacer un bloc déjà placé pour en libérer un autre à un arrêt intermédiaire — voir [phase 11](phase/phase-11-rejeu-trajet.md)) : une préférence d'optimisation et un avertissement informatif, **jamais une contrainte bloquante**, même principe et même raison que les essieux ci-dessus — un transpalette manœuvre difficilement dans un chargement complet, mais l'app ne doit jamais imposer une rigidité qui prive la personne sur le terrain de son autonomie ;
- **minimiser le nombre de camions utilisés** : une livraison peut nécessiter plusieurs camions si un seul ne suffit pas (poids/volume/dimensions), mais le nombre de camions effectivement engagés doit rester le plus faible possible plutôt que de répartir la charge arbitrairement sur toute la flotte disponible — chaque camion en plus a un coût réel (chauffeur, trajet, planning).

## Marge de sécurité sur les tailles

Les dimensions saisies (chariots comme camions) sont des valeurs théoriques ; la réalité terrain (mesures approximatives, tolérances de fabrication, arrimage) est presque toujours un peu moins favorable. Le moteur applique donc par défaut une marge de sécurité qui réduit la capacité *utilisable* du camion (jamais celle des blocs, dont les tailles sont trop variées pour une marge uniforme côté bloc) — voir `engine/validation.py`. Cette marge est une politique interne au moteur, pas une donnée à saisir : l'utilisateur continue de renseigner les dimensions réelles telles quelles (voir [product.md](product.md)).

## Approche

1. Modéliser le problème comme un bin packing 3D contraint (une instance = un camion à remplir).
2. Utiliser OR-Tools / CP-SAT (voir [architecture.md](architecture.md)) pour la résolution, avec un budget de temps limité (privilégier une solution correcte rapide à une solution optimale lente).
3. Vérifier systématiquement toutes les contraintes dures en sortie avant de considérer un plan comme valide — jamais de plan "probablement correct".
4. Les contraintes souples pilotent la fonction objectif, pas la validité.

## Non-objectif explicite

Ne pas chercher l'optimalité mathématique globale au prix de la robustesse ou du temps de calcul. Un plan "bon et rapide" a plus de valeur opérationnelle qu'un plan "optimal mais lent ou fragile".
