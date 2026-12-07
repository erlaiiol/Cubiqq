# Architecture

## Stack actuelle (post-pivot multi-tenant, phases 24-38)

Deux clients au-dessus de la même API/du même moteur — un par audience, pas un seul client
qui fait tout (voir [product.md](product.md) pour le détail des rôles) :

```
Flutter (app mobile — iOS / Android)          React / TypeScript (app web)
    rôle EMPLOYE : consultation terrain            rôle RESPONSABLE_LOGISTIQUE : gestion
    uniquement, aucun écran manager                complète (voir phase 35/36)
    depuis phase 37                                     │
         │                                              │
         └──────────────────┬───────────────────────────┘
                             ↓
                  API (HTTP/REST, FastAPI, Python)
                             ↓
              PostgreSQL (persistance, multi-tenant :
              entreprise_id scopé sur tout le modèle métier,
              voir phase 24)
                             ↓
                  Optimization Engine
                  ├── OR-Tools / CP-SAT (résolution des contraintes)
                  └── algorithmes géométriques (placement 3D, vues de coupe)
```

Un rôle `ADMIN` supplémentaire (sans interface dédiée à ce jour, appelé directement en API)
provisionne les entreprises clientes (tenants) et leur premier compte manager — voir
[phase 25](phase/phase-25-api-admin-entreprises.md).

**Mesure par caméra (AR) : essayée puis retirée.** La [phase 8](phase/phase-8-ar-camera.md)
avait intégré `ar_flutter_plugin_plus` (ARKit/ARCore) pour estimer les dimensions d'un bloc
côté mobile, désactivée par défaut faute d'appareil de test réel au moment de l'intégration.
Le code (et la dépendance) a été **entièrement retiré** en
[phase 37](phase/phase-37-recentrage-app-mobile-worker.md) — conséquence mécanique du
recentrage de l'app mobile sur la consultation terrain (le formulaire de création de bloc
qui l'utilisait n'existe plus côté mobile, couvert par le web). Reste ce que dit déjà le
principe directeur ci-dessous : la vision/caméra n'a jamais été le cœur de valeur, et
resterait de toute façon cantonnée à la mesure/l'identification en amont du moteur, jamais
la décision de placement elle-même.

## Principe directeur

> **Le moteur d'optimisation est déterministe. L'IA ne décide pas de la géométrie du chargement.**

Le placement des chariots dans un camion résulte d'un calcul algorithmique reproductible et vérifiable (contraintes dures/souples, voir [optimization.md](optimization.md)) — pas d'un modèle probabiliste. Cela garantit qu'un plan de chargement peut être audité, expliqué et fait confiance par les opérateurs.

La vision/IA reste cantonnée à **mesurer ou identifier** des chariots (dimensions estimées via caméra), en amont du moteur — jamais pour décider où placer un chariot ; une première tentative en ce sens (voir "Mesure par caméra" ci-dessus) a d'ailleurs été retirée faute de démontrer sa valeur en usage réel, cohérent avec le principe de ne rien construire sans besoin prouvé.

Voir aussi [vision.md](vision.md) : au-delà de la géométrie, l'ambition à moyen terme est d'optimiser l'ensemble du fonctionnement logistique à partir de la donnée accumulée (contraintes, défauts, qualités, comportements). Cette extension reste soumise au même principe directeur — un calcul vérifiable sur données réelles, jamais un modèle opaque — et n'est pas construite avant qu'un usage réel en démontre le besoin (voir roadmap.md).

## Découplage volontaire

Le moteur de calcul (modèle de données + optimisation + placement) doit rester **indépendant de l'interface** :

- Testable en ligne de commande / API seule, sans app mobile.
- L'app Flutter est un client parmi d'autres possibles.
- Aucune dépendance du noyau de calcul vers Flutter, ARKit/ARCore, etc.

Cette séparation est ce qui permet de développer et valider le cœur de valeur (voir [vision.md](vision.md)) avant d'investir dans l'UI ou la caméra.
