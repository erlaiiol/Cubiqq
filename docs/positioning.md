# Positioning

Ce document répond à une question différente de [vision.md](vision.md) (pourquoi ce projet existe) et de [product.md](product.md) (ce qu'il fait) : **comment le présenter et le situer face aux alternatives**, pour un pitch, une démo client ou un alignement interne. À mettre à jour à mesure que le produit évolue et surtout dès qu'un premier usage réel apporte des retours (voir [roadmap.md](roadmap.md)).

## En une phrase

Cubiqq calcule et affiche, en quelques secondes et directement sur le terrain, un plan de chargement de camion valide (poids, volume, essieux, ordre de déchargement) à partir des chariots/palettes et camions réels d'une mission — là où l'alternative est soit l'expérience "à l'œil" d'un employé, soit un logiciel de planification pensé pour un planificateur au bureau, pas pour la personne qui charge.

## Le problème (rappel)

Composer un camion (quoi charger, dans quel ordre, comment l'agencer) est aujourd'hui une charge mentale reposant sur l'expérience individuelle, sans outil qui transforme ce raisonnement en calcul et en représentation visuelle exploitable sur le quai. Détail complet dans [vision.md](vision.md).

## Alternatives concurrentes actuelles

### 1. Le statu quo : "à l'œil", sans outil

L'alternative la plus fréquente n'est pas un concurrent logiciel : c'est l'absence d'outil — un chargeur ou un responsable logistique qui arbitre au feeling, sur la base de l'habitude. Pas de trace du raisonnement, pas de garantie de respect du poids max ou de la répartition par essieu, pas de plan réutilisable si la personne expérimentée est absente. C'est l'alternative que [vision.md](vision.md) cible en premier lieu.

### 2. Les logiciels de chargement 3D existants

Une catégorie de logiciels de "load planning" / bin packing 3D existe déjà : [3DBinPacking](https://www.3dbinpacking.com/fr/loading-optimization-software/), [PackSolver (AtOptima)](https://atoptima.fr/solutions/applications/chargement-positionnement/), [LoadOptimizer.ai](https://www.loadoptimizer.ai/), [SCOP Bin Packing (EuroDecision)](https://www.eurodecision.com/offres/plateforme-optimisation-supply-chain/logiciel-doptimisation-du-chargement-scop-bin-packing), [Cargo-Planner](https://sourceforge.net/software/compare/Cargo-Planner-vs-EasyCargo/) et [EasyCargo](https://www.easycargo3d.com/en/). Constat structurel commun à ces outils :

- **Pensés pour un planificateur, pas pour le terrain** : l'usage central est une interface web/desktop où on saisit des SKU/colis pour produire un plan ; la version mobile, quand elle existe, est en lecture seule (le cas d'[EasyCargo](https://www.easycargo3d.com/en/journal/easycargo-tablet-app/), dont l'app mobile permet de consulter/partager un plan créé sur le web, sans le créer ni l'éditer).
- **Calculateurs génériques, pas intégrés à l'opération réelle** : ils optimisent un chargement isolé (un container, une commande) mais ne connaissent pas la mission, le trajet à plusieurs arrêts ni l'historique des blocs d'une flotte — chaque calcul repart d'une saisie ad hoc.
- **Pas de lien avec le déroulé réel de la tournée** : peu ou pas de "rejeu" arrêt par arrêt, pas d'explication du placement en langage compréhensible pour l'exécutant.

### 3. Les TMS et suites logistiques généralistes

Des suites de gestion de flotte/tournées plus larges existent (planification de tournées, GPS, gestion de parc) mais traitent rarement le **comment charger géométriquement** comme un problème de premier plan — et Cubiqq ne cherche volontairement pas à les remplacer (voir "Ce que ce n'est pas" dans [vision.md](vision.md)).

## Ce qui différencie Cubiqq

- **Terrain d'abord pour l'exécutant, pas un export d'un outil desk.** L'app mobile Flutter, recentrée sur la seule consultation terrain depuis le [pivot multi-tenant](roadmap.md) (phases 24-38 : gestion → web manager, phases 35-36 ; mobile → worker seul, [phase 37](phase/phase-37-recentrage-app-mobile-worker.md)), reste le point d'entrée de la personne qui charge : plan, trajet du jour, calendrier, en quelques secondes, sans formation. Le manager gère désormais depuis une app web dédiée — deux interfaces, une par audience, jamais un seul client généraliste qui sert mal les deux usages.
- **Intégré à l'opération réelle, pas un calculateur isolé.** Le calcul se lance directement depuis une mission : flotte, blocs et ordre de tournée sont dérivés des tâches réelles (journées / missions / trajets / arrêts / tâches, [phase 6](phase/phase-6-missions-trajets.md)), sans ressaisie. La planification peut même être **automatique** dès la création de la mission, en minimisant le nombre de camions utilisés ([phase 13](phase/phase-13-planification-automatique.md)).
- **Rejeu arrêt par arrêt et plan expliqué.** Le plan n'est pas une photo statique : on peut "swiper" l'état du chargement à chaque étape du trajet, et comprendre *pourquoi* un bloc est placé à tel endroit ([phase 11](phase/phase-11-rejeu-trajet.md)) — un niveau de transparence que les outils desk génériques n'offrent pas.
- **Un moteur déterministe et vérifié, jamais un algorithme opaque.** OR-Tools/CP-SAT, contraintes dures vérifiées à 100 % en sortie, jamais de plan "probablement correct" (voir [architecture.md](architecture.md) et [optimization.md](optimization.md)) — un plan peut être audité et expliqué, pas juste "fait confiance" à une boîte noire.
- **Le calcul assiste, il ne bride jamais.** Essieux, centre de gravité, anti-manutention sont des préférences d'optimisation avec avertissement informatif, jamais des blocages ([phase 9](phase/phase-9-optimisations-avancees.md), [phase 11](phase/phase-11-rejeu-trajet.md)) — décision produit actée explicitement pour ne jamais priver le terrain de son autonomie de jugement, à l'opposé d'outils qui imposent une rigidité théorique déconnectée de la réalité.
- **Saisie minimale.** Trois choses seulement sont demandées au responsable logistique : la flotte, les blocs, et rien d'autre — marge de sécurité, minimisation du nombre de camions, placement géométrique restent un calcul du moteur (voir [product.md](product.md)).

## Catégorie de marché revendiquée

Cubiqq ne se positionne pas comme un "logiciel de bin packing 3D" (catégorie déjà occupée par des outils desk matures) ni comme un TMS. Il se positionne comme un **outil opérationnel de terrain pour le chargement de flotte**, à la croisée de trois catégories existantes (bin packing 3D, gestion de mission/tournée, application mobile terrain) mais dont aucune n'adresse directement la personne qui charge, au moment où elle charge, avec le contexte réel de sa mission.

## Segment cible

Le profil pour lequel Cubiqq apporte le plus de valeur :

- PME/ETI de **transport ou logistique avec flotte de camions et chargement mixte** (chariots à roulettes, palettes, colis divers de tailles variables) — pas du fret conteneurisé homogène.
- Organisation où le chargement repose aujourd'hui sur l'**expérience individuelle** de quelques employés clés (risque de dépendance à une personne), sans outil dédié.
- Missions à **plusieurs arrêts/destinations** (tournées de livraison), où l'ordre de déchargement et la répartition par camion ont un vrai enjeu opérationnel — pas un trajet simple point A → point B.
- Contexte où l'**affectation chariot → destination** existe déjà (système de numérotation/identification côté client) : Cubiqq prend le relai sur le *comment charger*, il ne remplace pas cette brique (voir [vision.md](vision.md)).

## Tendances de marché qui jouent en faveur de Cubiqq

- Digitalisation progressive du dernier kilomètre et des opérations d'entrepôt, avec une pression croissante sur l'efficacité (coût du carburant, coût par camion engagé).
- Tension sur la main-d'œuvre logistique qualifiée : un outil qui réduit la dépendance à l'expérience individuelle d'un chargeur devient plus critique quand cette expertise est rare ou tourne (turnover, intérim — origine même du projet, voir [vision.md](vision.md)).
- Attentes croissantes de traçabilité/auditabilité des plans de chargement (répartition de charge, essieux) sans que cela ne devienne une rigidité qui bride le terrain — un équilibre que peu d'outils du marché formalisent explicitement.

## Où en est le produit aujourd'hui (honnêteté requise)

Le noyau (modèle de données, moteurs d'affectation/placement 3D, visualisation,
mission/trajets, rejeu, planification automatique) est **codé, testé et vérifié
manuellement**. Le produit a depuis traversé un second changement structurant, le **pivot
multi-tenant** (phases 24-38, voir [roadmap.md](roadmap.md)) : d'un déploiement
mono-entreprise à un modèle à trois audiences — un rôle `ADMIN` qui provisionne les
entreprises clientes, un manager (`RESPONSABLE_LOGISTIQUE`) qui gère désormais depuis une
**app web dédiée** (React/TypeScript, phases 35-36), et un exécutant terrain (`EMPLOYE`)
sur une **app mobile recentrée** sur la seule consultation ([phase 37](phase/phase-37-recentrage-app-mobile-worker.md)).
L'isolation entre entreprises clientes (une ne peut jamais lire/modifier les données d'une
autre) a fait l'objet d'un audit transverse dédié, endpoint par endpoint, en
[phase 38](phase/phase-38-durcissement-multi-tenant-doc.md).

Deux nuances honnêtes sur ce pivot : d'abord, une tentative de mesure de dimensions par
caméra (AR, [phase 8](phase/phase-8-ar-camera.md)) a été codée puis **entièrement retirée**
en phase 37, faute d'avoir jamais démontré sa valeur en usage réel — le produit n'hésite
pas à défaire ce qu'il a construit quand ça ne prouve rien, cohérent avec le refus
d'inventer des résultats non démontrés (voir plus bas). Ensuite, les optimisations
avancées de la [phase 9](phase/phase-9-optimisations-avancees.md) restent partiellement
terminées par manque de retour d'usage réel.

Ce qui **manque encore pour un positioning pleinement prouvé** : un déploiement en usage
réel chez un client — la multiplication récente des rôles/interfaces (web manager, mobile
worker, admin plateforme) n'a *elle non plus* pas encore été éprouvée par un vrai client en
production (la démo du 2026-09-04 chez un premier prospect était une démo, pas un
déploiement). Le produit refuse délibérément d'inventer des résultats ou des
retours qui n'existent pas encore. Le positioning doit donc, pour l'instant, s'appuyer sur
la rigueur du moteur, la clarté de la proposition de valeur et la rigueur de l'isolation
multi-tenant démontrée par l'audit de phase 38 — pas sur des références clients ou un ROI
mesuré — et être mis à jour dès qu'un premier usage réel les fournira.

## Ce que Cubiqq n'est pas (rappel)

Pas un outil de gestion de flotte complet (GPS, planning de tournées), pas un outil de reconnaissance visuelle automatique en l'état, pas un remplaçant du système d'attribution chariot → camion existant. Détail dans [vision.md](vision.md).
