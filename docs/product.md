# Produit

## Modèle conceptuel

```
CAMION
├── dimensions intérieures (L x l x h)
├── volume
├── poids maximum
├── contraintes d'essieux
└── autres contraintes (portes, hauteur de quai, ...)

BLOC (unité de charge : chariot ou palette)
├── ID
├── type de mobilité (chariot 4 roues tournantes / chariot 2 roues / palette / porté manuellement)
├── dimensions (L x l x h)
├── volume
├── poids
├── destination
├── orientation autorisée (rotable ou non)
├── empilabilité (empilable / non empilable, charge max supportée)
├── fixation du contenu (filmé / sanglé / stable sans fixation)
├── contraintes particulières (fragile, ne pas coucher, ...)
└── composition (optionnelle, voir phase 17 ci-dessous) : quels PRODUITs, en quelle quantité
```

## Catalogue produits/boîtes (phase 17) et composition d'un bloc

`PRODUIT` est la ressource de base du système, au même titre que `CAMION`/`EMPLOYE`
("ressources", voir [phase 31](phase/phase-31-aptitude-disponibilite-ressources.md)) —
note ajoutée le 2026-09-17 : "produit/ressource avant boîte" n'est qu'une reformulation
conceptuelle, `Produit` précède déjà structurellement `Boite`/`Bloc` dans le modèle.

```
PRODUIT (l'article transporté)
├── nom, dimensions/poids unitaires
├── stock total (ajusté automatiquement à la clôture d'une mission, phase 18)
└── prix d'achat / prix de vente unitaires (phase 32 — deux notions distinctes,
    la marge commerciale dérivée n'est jamais confondue avec le coût d'exploitation)

BOITE (un conditionnement réutilisable, optionnel)
├── dimensions/poids à vide, stock total
├── prix unitaire
└── capacités déclarées : combien de tel PRODUIT elle peut contenir

BLOC.composition (voir ci-dessus)
├── liste de (PRODUIT, quantité)
├── prix figé au moment de l'écriture (phase 30 — un historique passé ne bouge plus si le
│   catalogue change ensuite)
└── sert à dériver : valeur transportée (phase 20), estimation taille/poids du bloc,
    disponibilité datée du stock (phase 18)
```

## Clients, lieux et contraintes de trajet (phase 28)

Deux entités distinctes, correction actée le 2026-09-17 après un premier schéma erroné :

```
CLIENT (relationnel : la personne/l'entreprise avec qui on est en relation)
├── contact, comportement, remise/délai de paiement négociés
├── statut de la relation : indicateurs calculés (valeur, fréquence, tendance — phase 29)
│   + statut ajustable manuellement par le manager, jamais l'un sans l'autre
└── peut avoir plusieurs LIEUx

LIEU (physique : l'emplacement réel où on livre/récupère — la destination réelle
      rattachée à un Bloc/Arrêt, pas le Client)
├── adresse, hauteur de quai, horaires d'accès
├── accès poids lourd : tonnage max, gabarit max (jamais un simple booléen)
└── peut exister sans Client connu (client_id optionnel)

Les deux portent un journal d'observations daté/catégorisé (jamais un champ "notes" texte
libre, voir "Modéliser pour l'accumulation" dans development-rules.md) — ces contraintes
sont toujours un avertissement informatif réutilisé à chaque trajet, jamais une contrainte
dure du moteur (cohérent avec "le calcul assiste, il ne bride jamais").
```

## Organisation opérationnelle (phase 6)

```
JOURNÉE (le temps alloué à la validation des tâches des missions)
└── MISSION (un ou plusieurs employés affectés à un ou plusieurs trajets)
    └── TRAJET (séquence ordonnée de tâches)
        ├── ARRÊT (un lieu/étape, un rang de passage — peut porter plusieurs tâches)
        └── TÂCHE (chargement / dépôt / récupération / déchargement)
            ├── un camion
            ├── un arrêt (requis pour dépôt/récupération, absent pour chargement/déchargement)
            └── un ou plusieurs BLOCs concernés
```

Un calcul de plan de chargement peut désormais se lancer directement depuis une mission :
la flotte, les blocs et l'ordre de tournée sont dérivés de ses tâches, sans ressaisie manuelle
(voir [phase 6](phase/phase-6-missions-trajets.md)).

## Flux fonctionnel

```
Entrée
  → liste des chariots + camions disponibles
  → (l'affectation chariot → destination/camion existe déjà côté client,
     ce projet peut la recevoir en entrée ou la recalculer si besoin)

Traitement
  → attribution (si non fournie en entrée)
  → optimisation du chargement (placement 3D)
  → vérification poids / volume / répartition / essieux

Sortie
  → plan de chargement (position de chaque chariot dans le camion)
  → vue du dessus (plan de sol)
  → vue arrière (coupe verticale, ordre de déchargement visible)
  → ordre de chargement (séquence d'actions pour l'employé)
  → alertes (surpoids, volume dépassé, incompatibilité, etc.)
```

## Utilisateurs cibles

Trois rôles depuis le pivot multi-tenant (phases 24-38, voir [roadmap.md](roadmap.md)),
chacun avec sa propre interface — plus un seul client mobile faisant tout :

- **`ADMIN`** (l'éditeur de la plateforme) : provisionne les entreprises clientes (tenants)
  et leur premier compte manager. N'a accès à aucune donnée métier d'une entreprise cliente
  (voir [phase 25](phase/phase-25-api-admin-entreprises.md)).
- **`RESPONSABLE_LOGISTIQUE`** (le manager, un par entreprise cliente ou plus) : crée/édite
  camions, blocs, produits/boîtes, clients/lieux, missions/trajets, lance le calcul, gère
  les comptes de son équipe. Utilise l'**app web** (React/TypeScript,
  [phase 35](phase/phase-35-app-web-fondations.md)/
  [36](phase/phase-36-app-web-parite-manager.md)) — le point d'entrée principal du manager
  depuis la phase 36.
- **`EMPLOYE`** (le chargeur/l'intérimaire sur le terrain) : consulte le plan de chargement,
  le trajet du jour, le contenu/l'évolution du camion, le calendrier. Utilise l'**app
  mobile** Flutter, recentrée sur cette seule consultation depuis
  [phase 37](phase/phase-37-recentrage-app-mobile-worker.md) — plus aucun écran de
  création/édition manager côté mobile. Doit pouvoir comprendre le plan en quelques
  secondes, sans formation.

Compte permanent ou intérimaire = même rôle `EMPLOYE`, seule la durée d'expiration du
compte provisionné diffère (voir
[phase 26](phase/phase-26-comptes-equipe-multi-tenant.md)).

## Exigence transverse

L'interface doit rester lisible et actionnable pour quelqu'un qui n'a pas de temps à consacrer à "réfléchir" — le calcul fait le travail, l'humain valide et exécute.

## Ce qui est demandé au responsable logistique

L'enjeu de saisie pour le responsable logistique se résume à trois choses, et rien de plus : les bonnes dimensions de camion (la **flotte** disponible, qui peut compter plusieurs camions pour une même livraison — voir [optimization.md](optimization.md)), et le contenu/la taille des **blocs** à transporter. Tout le reste (marge de sécurité sur les tailles, minimisation du nombre de camions utilisés, placement géométrique) est un calcul du moteur, jamais une saisie supplémentaire — cohérent avec l'exigence de simplicité ci-dessus.

Ce triptyque reste le minimum strictement nécessaire pour lancer un calcul en mode ad hoc (`camion_ids`/`bloc_ids` explicites). La couche mission/trajet/tâche de la [phase 6](phase/phase-6-missions-trajets.md) est une organisation **optionnelle** par-dessus ce noyau — elle sert à ne pas ressaisir la flotte/les blocs/l'ordre de tournée à chaque calcul quand une mission réelle les structure déjà, pas une charge de saisie supplémentaire imposée systématiquement.
