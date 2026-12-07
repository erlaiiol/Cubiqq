# Phase 28 — Clients, lieux et contraintes de trajet réutilisables

**Statut : terminée**

## Objectif

Aujourd'hui, une destination est un simple champ texte libre (`BlocORM.destination`,
`Arret` — voir [phase 6](phase-6-missions-trajets.md)) : aucune information n'est
mémorisée d'une mission à l'autre sur un lieu de livraison donné. Le besoin exprimé porte
sur deux catégories d'information bien distinctes, qu'il ne faut pas confondre dans une
seule entité :

- **Le Client** — la personne/l'entreprise avec qui on est en relation : contact, et ses
  défauts/qualités/comportements *relationnels* constatés (ex. paye en retard, flexible
  sur les horaires, litiges fréquents).
- **Le Lieu** — un emplacement physique où on livre/récupère : adresse, hauteur de quai,
  accès poids lourd, horaires d'accès du site. Une contrainte physique dépend du **lieu**,
  pas de l'interlocuteur — un même client peut avoir plusieurs lieux (plusieurs
  entrepôts), et un lieu peut être connu avant même de savoir quel client l'occupe.

C'est donc le **Lieu**, pas le Client, qui est la destination réelle rattachée à un
Bloc/Arrêt — le Client est une information relationnelle optionnelle rattachée au Lieu.

Précision actée sur la finalité (voir [vision.md](../vision.md)) : cette saisie n'a pas
qu'une valeur immédiate — l'ambition à moyen terme est que la donnée accumulée serve à
optimiser l'ensemble du fonctionnement logistique, pas seulement le placement en camion.
Conséquence directe sur le schéma ci-dessous : un défaut/comportement constaté n'est
**jamais** capturé comme un simple champ "notes" texte libre écrasé à chaque mise à jour —
il est daté et catégorisé pour rester exploitable dans le temps (voir
development-rules.md, règle "Modéliser pour l'accumulation").

## Décisions actées avec l'utilisateur avant codage

1. **Deux entités distinctes** : `Client` (relationnel — contact, comportement) et `Lieu`
   (physique — adresse, contraintes d'accès), toutes deux rattachées à une entreprise
   (voir [phase 24](phase-24-multi-tenant-fondations.md)).
2. **`Lieu.client_id` est optionnel** (FK nullable) : un lieu peut exister sans client
   connu ; un client peut avoir plusieurs lieux.
3. **`BlocORM.destination` et `Arret` se rattachent à un `Lieu`** (FK `lieu_id`, nullable
   pendant la transition — le texte libre existant reste utilisable en secours tant
   qu'aucun Lieu formel n'a été créé), jamais directement à un `Client`.
4. **Accès poids lourd — détail combiné** : des champs chiffrés (`tonnage_max_kg`,
   `gabarit_max_hauteur_cm`, `gabarit_max_largeur_cm`) quand la contrainte est connue sous
   cette forme, **et** un champ court catégorisé `type_restriction_circulation` pour les
   cas non réductibles à un chiffre (ex. "interdit 8h-10h", "PL > 19T interdits") — pas un
   simple booléen (décision corrigée en cours de conception : un booléen perdait
   l'information réellement utile sur le terrain).
5. **Défauts/qualités/comportements = journal d'observations daté et catégorisé**, jamais
   un champ "notes" isolé — rattachable au Client (comportement/relation) et/ou au Lieu
   (constat physique ponctuel pas encore formalisé en champ stable, ex. "quai encombré ce
   jour-là").
6. **Le calcul n'est jamais bloqué par une contrainte de Lieu** : cohérent avec la
   philosophie déjà actée en [phase 9](phase-9-optimisations-avancees.md)/
   [phase 11](phase-11-rejeu-trajet.md) ("le calcul assiste, il ne bride jamais") — une
   contrainte de Lieu (ex. hauteur de quai) est affichée comme information/avertissement à
   l'arrêt concerné, jamais une contrainte dure du moteur de placement.
7. *(Ajouté le 2026-09-17, avant codage)* **Coordonnées GPS du Lieu**, nullables. Décision
   initiale ("pas de géocodage à ce stade") revue : une coordonnée est une colonne quasi
   gratuite à poser maintenant (deux nombres nullables) et coûteuse à rattraper plus tard
   si un jour une optimisation de tournée ou un calcul de distance en a besoin — cohérent
   avec le principe d'accumulation (voir vision.md). Ça ne veut pas dire construire un
   géocodage maintenant (aucune saisie automatique depuis l'adresse dans cette phase) :
   uniquement deux champs saisissables manuellement, exploités plus tard si besoin.
8. *(Ajouté le 2026-09-17, avant codage)* **Conditions commerciales sur le Client**
   (délai de paiement, tarif négocié) : la valeur d'un client pour l'entreprise
   ([phase 29](phase-29-historique-valeur-client.md)) dépend aussi de ses conditions de
   paiement, pas seulement du volume livré — sans ce champ, "valeur du client" resterait
   une mesure partielle.

## Proposition de schéma — à valider avant migration

Colonnes typées explicites plutôt qu'un champ JSON générique (cohérent avec
development-rules.md : pas d'abstraction prématurée, un champ générique empêcherait le
moteur/l'UI de raisonner sur des types connus). Deux tables d'observations séparées
(Client/Lieu) plutôt qu'une table générique polymorphique : seuls ces deux cas sont
démontrés à ce stade — pas assez pour justifier une abstraction commune (voir
development-rules.md, "trois lignes similaires valent mieux qu'une abstraction
prématurée") ; à revisiter si Camion/Bloc ont un jour le même besoin.

```
CLIENT (entreprise_id)
├── nom                            (texte, requis)
├── contact_nom                    (texte, optionnel)
├── contact_telephone              (texte, optionnel)
├── delai_paiement_jours           (nombre, optionnel — conditions commerciales)
├── remise_pourcentage             (nombre, optionnel — ajouté le 2026-09-17, voir
│                                    phase 32 : contrairement à tarif_negocie_note
│                                    ci-dessous, une valeur numérique actionnable dans un
│                                    calcul de marge, pas seulement une mémoire humaine)
├── tarif_negocie_note             (texte court, optionnel — pas un moteur de tarification,
│                                    juste une mémoire du taux/remise convenu à l'oral/au
│                                    contrat ; formaliser un vrai barème n'est pas demandé)
└── actif                          (soft-delete, cohérent avec api/corbeille.py)

LIEU (entreprise_id)
├── nom                            (texte, requis — ex. "Entrepôt Nord")
├── adresse                        (texte libre, optionnel — pas de géocodage automatique)
├── latitude / longitude           (nombres, optionnels — saisis manuellement pour l'instant,
│                                    posés dès maintenant pour ne pas bloquer une future
│                                    optimisation de tournée/calcul de distance)
├── client_id                      (FK Client, optionnel)
├── hauteur_quai_cm                (nombre, optionnel)
├── horaire_livraison_debut        (heure, optionnel)
├── horaire_livraison_fin          (heure, optionnel)
├── tonnage_max_kg                 (nombre, optionnel — accès poids lourd)
├── gabarit_max_hauteur_cm         (nombre, optionnel — accès poids lourd)
├── gabarit_max_largeur_cm         (nombre, optionnel — accès poids lourd)
├── type_restriction_circulation   (texte court, optionnel — ex. "interdit 8h-10h")
├── zone_faible_emission           (booléen, optionnel)
└── actif                          (soft-delete)

OBSERVATION_CLIENT (entreprise_id)     -- comportement / relation
├── client_id                      (FK Client, requis)
├── categorie                      (enum : QUALITE / DEFAUT / COMPORTEMENT / AUTRE)
├── score                          (entier 1-5, optionnel — ajouté le 2026-09-17, voir
│                                    phase 32 : signal numérique simple à côté du texte,
│                                    pour une tendance quantitative sans analyse de texte)
├── constate_le                    (date, requis)
├── texte                          (texte, requis — description du constat)
├── mission_id                     (FK Mission, optionnel — contexte si observé en mission)
└── cree_par_id                    (FK Utilisateur)

OBSERVATION_LIEU (entreprise_id)       -- constat physique ponctuel, pas encore un champ stable
├── lieu_id                        (FK Lieu, requis)
├── categorie                      (enum : QUALITE / DEFAUT / AUTRE)
├── constate_le                    (date, requis)
├── texte                          (texte, requis)
├── mission_id                     (FK Mission, optionnel)
└── cree_par_id                    (FK Utilisateur)
```

Cette liste de champs reste un point de passage explicite à confirmer/ajuster avec
l'utilisateur avant d'écrire la migration — ne pas coder cette phase sans ce passage.

## Périmètre technique

- `api/models.py::ClientORM`, `LieuORM`, `ObservationClientORM`, `ObservationLieuORM`
  (champs ci-dessus une fois validés).
- `BlocORM.destination` et `Arret` : ajout `lieu_id` (FK `LieuORM`, **nullable**) — le
  texte libre existant reste utilisable en secours tant qu'aucun Lieu formel n'a été créé
  pour cet emplacement (pas de rupture du flux de saisie rapide déjà en place).
- Nouveaux routeurs `api/routers/clients.py` et `api/routers/lieux.py` : CRUD standard,
  scopés entreprise (voir phase 24), corbeille (`api/corbeille.py`) réutilisée pour le
  soft-delete ; endpoints imbriqués `POST/GET /clients/{id}/observations` et
  `POST/GET /lieux/{id}/observations` pour le journal d'observations.
- Affichage des contraintes du Lieu rattaché comme avertissement informatif sur l'écran
  d'un arrêt/trajet (Flutter, puis web une fois la [phase 35](phase-35-app-web-fondations.md)
  en place) — pas de nouvelle contrainte dure dans `engine/`.
- Note pour un futur ajustement (hors périmètre de cette phase) : les fiches PDF de la
  [phase 19](phase-19-fiches-pdf-logistiques.md) pourraient à terme afficher le contact du
  Client rattaché au Lieu plutôt que rien — à évaluer une fois cette phase livrée, pas
  anticipé ici.

## Tâches

- [x] Valider le schéma `Client`/`Lieu`/observations avec l'utilisateur (champ par champ).
- [x] Migration Alembic (`clients`, `lieux`, `observations_client`, `observations_lieu`,
      `lieu_id` sur `blocs`/`arrets`) — `0f9bbf223581_clients_lieux_observations.py`.
- [x] `api/routers/clients.py`, `api/routers/lieux.py` (CRUD, scopés entreprise, corbeille,
      endpoints d'observations imbriqués).
- [x] Affichage des contraintes de Lieu comme avertissement informatif (Flutter) —
      `TrajetDetailScreen`, lecture seule via `LieuxProvider`/`Lieu.aDesContraintes` (la
      création/modification d'un Lieu reste réservée à l'app web manager, voir
      [phase 35](phase-35-app-web-fondations.md)).
- [x] Tests backend (CRUD, isolation entreprise dans `test_isolation_multi_tenant.py`,
      non-blocage du moteur par une contrainte de Lieu — `engine/` ne référence aucune
      contrainte de Lieu) et Flutter.

## Critères de validation (Definition of Done)

- [x] Un manager crée un Lieu avec ses contraintes physiques, le rattache optionnellement à
      un Client, et le rattache à un Bloc/Arrêt ; l'information réapparaît automatiquement à
      chaque trajet qui y correspond, sans ressaisie.
- [x] Un même Client peut être rattaché à plusieurs Lieux ; un Lieu peut exister sans Client
      connu.
- [x] Une contrainte de Lieu (ex. hauteur de quai dépassée, tonnage max dépassé) produit un
      avertissement visible, jamais un blocage du calcul de placement.
- [x] Un Bloc/Arrêt sans Lieu rattaché continue de fonctionner avec le texte libre existant
      (aucune régression du flux de saisie actuel).
- [x] Isolation entreprise vérifiée (un Client/Lieu d'une entreprise n'est jamais
      visible/utilisable par une autre).
- [x] Aucune régression sur les phases 1 à 27 — suite backend (282 tests) et Flutter (57
      tests) au vert.
