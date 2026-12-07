# Phase 40 — Déclaration de perte produit (terrain → validation manager)

**Statut : terminée (code trouvé déjà livré le 2026-09-20 lors de l'exécution de la
[phase 39](phase-39-demo-virtuelle-commerciale.md), sans que les cases ci-dessous ni cette section
n'aient été mises à jour à l'époque — corrigé ici après vérification, voir "Notes de complétion").
Voir aussi la [phase 41](phase-41-capture-terrain-validation-qr.md), qui généralise le workflow
`DECLAREE`/`VALIDEE`/`REJETEE` défini ici à d'autres captures terrain et ajoute un mécanisme de
QR-pointeur pour accélérer la validation manager — cette phase 40 reste la référence du
vocabulaire.**

## Objectif

Deux lacunes réelles, vérifiées dans le code (pas supposées) :

1. La fiche client PDF ([phase 19](phase-19-fiches-pdf-logistiques.md)) imprime un
   "Commentaire (manquement / erreur constatée)" (`api/fiches_pdf.py:217`) — une simple ligne
   blanche à remplir **à la main**, jamais numérisée, jamais reconnectée à quoi que ce soit.
2. `Produit.stock_total` ([phase 18](phase-18-disponibilite-stock-produit.md)) n'est ajusté
   qu'une seule fois, à la clôture de la mission (`api/routers/missions.py::_ajuster_stock_produits`),
   sur la base de la composition **déclarée** du bloc — en supposant que tout ce qui est
   déposé/récupéré arrive intact. Aucun mécanisme ne corrige ce stock quand une partie du
   contenu est cassée/perdue sur le terrain (ex. vaisselle cassée lors d'une livraison ou
   d'une récupération).

Cette phase ferme cet écart : un employé (souvent intérimaire) déclare une perte
structurée (produit + quantité) directement sur la tâche concernée, mais cette déclaration
ne doit affecter le stock qu'une fois **validée par le manager** — les employés/intérimaires
se trompent, la donnée ne doit jamais entrer en base sans passage par ce filtre.

## Vérification préalable de l'état du code (2026-09-19, avant rédaction de cette phase)

Demandée explicitement par l'utilisateur avant d'écrire cette fiche, pour ne pas rédiger une
phase sur une base obsolète :

- **Aucun fichier Python de `api/`/`engine/` modifié depuis la phase 34** (vérifié par mtime) —
  les modèles/routeurs/`api/marge.py` livrés par la phase 34 (`IncidentOperationnel`, corbeille,
  intégration marge) restent la base exacte à étendre, rien à réconcilier côté backend.
- **Phase 35 (app web fondations) terminée** entre-temps : le client web React existe
  (`web/`), manager-only (`RequireManager` refuse `EMPLOYE`/`ADMIN`), authentifié via
  `/auth/connexion` + `/auth/moi` (le rôle n'est pas dans le JWT).
- **Phase 36 (parité manager web) en cours**, pas terminée : onglets Camions/Blocs/Produits/
  Boîtes livrés (avec pattern corbeille) ; **onglet Missions/Trajets/Arrêts/Tâches pas encore
  livré**, ni Clients/Lieux, Comptes équipe, Statistiques, Paramètres. Consé­quence directe
  pour le périmètre technique ci-dessous : l'écran manager de validation de cette phase 40 ne
  peut pas dépendre d'un onglet Tâches web qui n'existe pas encore — il doit porter son propre
  contexte (mission/trajet/tâche/produits) de façon autonome.
- **Point de conception découvert en vérifiant `api/models.py`, pas supposé** : il n'existe
  **aucun lien entre `Utilisateur` et `Employe`**. `Employe` (`api/models.py:572`) porte
  explicitement dans son docstring : *"un compte `Utilisateur` peut être un compte
  synthétique partagé ([phase 26](phase-26-comptes-equipe-multi-tenant.md)), pas forcément une
  vraie personne identifiée — un `Employe` l'est toujours."* Impossible, donc, de résoudre
  "quel `Employe` correspond au compte `EMPLOYE` actuellement connecté" pour restreindre une
  déclaration aux tâches où *cet* employé est l'exécutant (`Tache.execute_par_id`). Vérifié
  aussi que ce n'est pas une exception : **aucun endpoit du projet ne scope l'accès `EMPLOYE`
  à un sous-ensemble de missions/tâches** (`missions.py`/`trajets.py`/`taches.py` — les seules
  restrictions actuelles liées à `EMPLOYE` sont des masquages de champs sensibles comme
  `marge_totale_eur`/`taux_horaire_eur`, jamais un filtrage de ressources). Cette phase suit
  donc la même granularité que le reste du backend : un compte `EMPLOYE` de l'entreprise peut
  agir sur n'importe quelle tâche active de son entreprise, jamais seulement "les siennes" —
  voir décision 5 ci-dessous.

## Décisions actées avec l'utilisateur avant codage

1. **Rattachement à une `Tache` de type `DEPOT`/`RECUPERATION`** (acté avec l'utilisateur) —
   pas à un `Bloc` ni à un `Arret` : cohérent avec la fiche client PDF, déjà générée par
   tâche/arrêt, où l'employé voit l'ensemble de ce qui était prévu à cet arrêt.
2. **Entité dédiée `DeclarationPerte`, distincte d'`IncidentOperationnel`** (phase 34, acté
   avec l'utilisateur) — pas de génération automatique d'un `IncidentOperationnel` à la
   validation. Le coût alimente `api/marge.py` directement depuis `DeclarationPerte`, sans
   passer par le journal d'incidents (qui reste un texte libre catégorisé, pas structuré par
   produit).
3. **Lignes structurées par produit** (JSONB, même pattern que `Bloc.composition` posé en
   phase 17/figé en phase 30) — `produit_id` + quantité perdue, jamais un champ texte libre ni
   un montant global saisi à la main : c'est le produit et sa quantité qui rendent la donnée
   exploitable (stock, coût), cohérent avec development-rules.md ("Modéliser pour
   l'accumulation").
4. **Workflow à trois états** : `DECLAREE` (création, aucun effet stock/marge) →
   `VALIDEE` (décrément stock + coût figé, action manager) ou `REJETEE` (aucun effet, la
   déclaration reste comme trace — jamais de suppression physique, jamais de corbeille : un
   statut `REJETEE` suffit déjà comme trace, contrairement à `IncidentOperationnel` qui lui a
   une vraie corbeille/restauration parce qu'il reste modifiable après coup).
5. **Écriture ouverte au rôle `EMPLOYE` pour la première fois du projet**, en création/
   modification tant que le statut reste `DECLAREE` — sans scoping par tâche assignée, pour la
   raison vérifiée ci-dessus (aucun lien `Utilisateur`↔`Employe`, aucun autre endpoint ne
   scope `EMPLOYE` à un sous-ensemble de tâches). Validation/rejet strictement réservés à
   `RESPONSABLE_LOGISTIQUE` (jamais `EMPLOYE`, jamais `ADMIN` — même convention que tout le
   reste du backend).
6. **Impact stock appliqué uniquement à la validation**, jamais à la déclaration — décrément
   direct de `Produit.stock_total` (clamp à 0, même garde-fou que
   `_ajuster_stock_produits`), **indépendant de l'état de la mission** (avant ou après sa
   clôture) : une correction additive à l'ajustement déjà fait à la clôture, jamais un
   remplacement de cette logique existante, jamais bloquant (cohérent avec le principe déjà
   acté ailleurs dans le projet — une perte non encore validée ne bloque ni la clôture de
   mission, ni rien d'autre).
7. **Coût figé à la validation** (pas à la déclaration) = Σ `quantite_perdue` ×
   `Produit.prix_achat_unitaire_eur` au moment de la validation — même principe de prix figé
   que les phases 30/32 (jamais recalculé après coup, même si le catalogue change ensuite).
   Alimente `api/marge.py` comme un coût de trajet/mission additionnel, avec la **même
   granularité que les incidents de la phase 34** (rattachement direct à la `Tache`, sommé au
   trajet via `Tache.trajet_id` puis à la mission — jamais de rattachement Camion/Bloc
   possible ici puisque cette phase ne rattache qu'à une `Tache`).
8. **Modifiable tant que `DECLAREE`** (l'auteur ou un manager corrige une erreur de saisie
   avant validation), plus aucune modification possible une fois `VALIDEE`/`REJETEE`.

*Points ci-dessus proposés par défaut compte tenu des deux décisions explicitement actées
(1 et 2) et de l'état réel du code vérifié ; à corriger avant/pendant le codage si un usage
terrain concret contredit l'un de ces choix (même pratique que la phase 28 pour Client/Lieu).*

## Périmètre technique

- `api/models.py` : nouvelle table `DeclarationPerteORM` (`entreprise_id`, `tache_id` FK
  `Tache` non nul, `lignes` JSONB — `[{produit_id, quantite_perdue}]` côté écriture, `+
  prix_achat_unitaire_eur_au_moment` figé côté lecture une fois validée —, `statut` enum
  `DECLAREE`/`VALIDEE`/`REJETEE`, `declare_par_id` FK `Utilisateur`, `declare_le`,
  `valide_par_id`/`valide_le` nullables, `commentaire_rejet` nullable, `cout_total_eur`
  nullable — figé à la validation seulement).
- Migration Alembic (table + enum), suivant le même schéma que
  `b5ed72a89883`/`ccdae1025196` (phase 34).
- `api/routers/declarations_perte.py` : `POST` (EMPLOYE/RESPONSABLE_LOGISTIQUE, tâche
  active de l'entreprise, type `DEPOT`/`RECUPERATION` uniquement, lignes limitées aux
  produits réellement présents dans la composition des blocs de la tâche — jamais un produit
  arbitraire), `GET`/`GET /{id}` (filtrable par `tache_id`/`statut`), `PUT` (auteur ou
  manager, statut `DECLAREE` uniquement), `POST /{id}/valider` et `POST /{id}/rejeter`
  (RESPONSABLE_LOGISTIQUE uniquement).
- `api/marge.py` : nouvelles fonctions `cout_pertes_trajet`/`cout_pertes_mission_directes`
  (même construction que `cout_incidents_trajet`/`cout_incidents_mission_directs` de la phase
  34), intégrées dans `cout_trajet`/`cout_mission`.
- `api/stock_produits.py` ou nouveau module dédié : application du décrément de stock à la
  validation (clamp à 0), figeage de `cout_total_eur`.
- Flutter (`app/lib/screens/trajet_detail_screen.dart` ou écran de tâche) : nouvelle action
  "Signaler une perte" accessible à `EMPLOYE`, formulaire limité aux produits de la
  composition des blocs de la tâche concernée.
- Web (`web/src/pages/`) : nouvelle vue "Pertes à valider" (liste des `DECLAREE`, actions
  Valider/Rejeter), **autonome par rapport à l'onglet Missions/Trajets/Tâches** (pas encore
  livré par la phase 36 à ce jour) — porte elle-même le contexte nécessaire (identifiants/
  libellés mission-trajet-tâche, produits, employé déclarant) sans dépendre de cet onglet.

## Tâches

- [x] `DeclarationPerteORM` (migration).
- [x] `api/routers/declarations_perte.py` (CRUD restreint par statut, valider/rejeter).
- [x] `api/marge.py` étendu (`cout_pertes_trajet`/`cout_pertes_mission_directes`).
- [x] Décrément de stock à la validation (clamp à 0), coût figé à la validation.
- [x] Flutter : action "Signaler une perte" (rôle `EMPLOYE`).
- [x] Web : vue "Pertes à valider" (rôle `RESPONSABLE_LOGISTIQUE`).
- [x] Tests (workflow complet déclaration/validation/rejet, impact stock, impact marge,
      garde-fou de rôle sur validation/rejet, isolation entreprise, lignes limitées aux
      produits de la tâche).

## Notes de complétion

Code trouvé déjà présent et fonctionnel lors de l'exécution de la
[phase 39](phase-39-demo-virtuelle-commerciale.md) (2026-09-20) : `api/routers/declarations_perte.py`
enregistré dans `api/main.py`, migration `bb12915f0b80_capture_terrain_observations_incidents_...`
appliquée, `api/marge.py::cout_pertes_trajet`/`cout_pertes_mission_directes` présents,
`app/lib/screens/declaration_perte_form_screen.dart` et `web/src/pages/PertesAValiderPage.tsx`
présents. Suites de tests exécutées pour vérifier ce constat plutôt que de le supposer :
`api/tests/test_declarations_perte.py` (pytest, 59 tests dont ce fichier passent), les tests
Flutter dédiés (`declarations_perte_provider_test.dart`, `declaration_perte_form_screen_test.dart`)
et `PertesAValiderPage.test.tsx` (vitest) — tous verts. Cette section et les cases ci-dessus
n'avaient pas été mises à jour au moment où le code a été livré (session antérieure non documentée
ici) ; corrigé après vérification pour éviter qu'une future session ne croie, comme la
[phase 39](phase-39-demo-virtuelle-commerciale.md) l'a cru un temps sur la foi d'une mémoire
obsolète, que cette phase reste à faire.

## Critères de validation (Definition of Done)

- Un compte `EMPLOYE` peut déclarer une perte sur une tâche de dépôt/récupération active de
  son entreprise ; cette déclaration n'affecte ni le stock ni la marge tant qu'elle n'est pas
  validée.
- Un `RESPONSABLE_LOGISTIQUE` peut valider ou rejeter une déclaration ; la validation
  décrémente `Produit.stock_total` (jamais négatif) et fige un coût qui apparaît dans la
  marge du trajet/de la mission concernée ; le rejet n'a aucun effet, la déclaration reste
  consultable.
- Un `EMPLOYE` ne peut ni valider ni rejeter une déclaration.
- Isolation entreprise vérifiée.
- Aucune régression sur les phases 1 à 39.
