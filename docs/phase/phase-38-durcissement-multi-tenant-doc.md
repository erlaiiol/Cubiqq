# Phase 38 — Durcissement sécurité multi-tenant et mise à jour documentation produit

**Statut : terminée**

## Objectif

Les phases 24 à 31 introduisent le changement le plus structurant de l'historique du
projet (multi-tenant, trois audiences, deux clients). Cette dernière phase ferme la boucle :
une revue de sécurité dédiée à l'isolation multi-tenant (au-delà des tests unitaires déjà
écrits phase par phase), et la mise à jour des documents de référence (product.md,
architecture.md, roadmap.md, positioning.md) qui décrivent encore, à ce stade, un produit
mono-entreprise à un seul client mobile.

## Décisions actées avec l'utilisateur avant codage

1. Cette phase ne livre aucune fonctionnalité nouvelle — uniquement de la revue et de la
   documentation, cohérent avec l'exigence déjà actée en
   [phase 12](phase-12-securite-fiabilite.md) ("Revue de sécurité explicite avant toute
   mise à disposition réelle").

## Périmètre technique

- **Revue de sécurité dédiée** (voir development-rules.md) :
  - Audit exhaustif, endpoint par endpoint, de la présence effective du scoping
    `entreprise_id` (pas seulement les endpoints touchés phase par phase — une revue
    transverse finale, y compris `corbeille.py`, `statistiques.py`, `fiches_pdf.py`).
  - Tentative active de contournement (IDOR) sur un jeu de données à deux entreprises :
    tenter systématiquement d'accéder/modifier une ressource d'une autre entreprise depuis
    chaque endpoint, avec chaque rôle.
  - Revue du CORS du client web (phase 35) : origine restreinte, pas de wildcard en
    production.
- **Mise à jour documentation** :
  - `docs/architecture.md` : schéma de stack mis à jour (deux clients — Flutter mobile
    worker, web manager — au-dessus de la même API/moteur).
  - `docs/product.md` : modèle conceptuel enrichi de `Client`/`Lieu`/contraintes de trajet
    (phase 28), du vocabulaire "Produit = Ressource de base" (note de
    [phase 17](phase-17-produits-et-boites.md) du 2026-09-17), et utilisateurs cibles mis
    à jour (ADMIN/manager/employé).
  - `docs/roadmap.md` : phases 24 à 38 intégrées à la table des matières, phases 14/15
    explicitement marquées comme remplacées.
  - `docs/positioning.md` : section "Où en est le produit aujourd'hui" mise à jour pour
    refléter le passage multi-tenant — honnêteté requise sur ce qui est nouvellement
    prouvé vs encore non testé en usage réel (cohérent avec le principe déjà en place dans
    ce document).

## Tâches

- [x] Audit transverse du scoping `entreprise_id` sur tous les endpoints.
- [x] Tests IDOR dédiés (deux entreprises, chaque rôle, chaque endpoint sensible).
- [x] Revue CORS.
- [x] Mise à jour `architecture.md`, `product.md`, `roadmap.md`, `positioning.md`, `vision.md`.

## Critères de validation (Definition of Done)

- Aucune fuite cross-tenant trouvée lors de l'audit ; toute anomalie trouvée est corrigée
  et couverte par un test de non-régression avant clôture de cette phase.
- Les quatre documents de référence décrivent fidèlement le produit tel qu'il existe à
  l'issue de la phase 37 — plus aucune mention obsolète d'un déploiement mono-entreprise
  ou d'un seul client mobile comme unique point d'entrée manager.

## Notes de complétion (2026-09-20)

**Audit transverse (lecture exhaustive, pas un échantillon)** : les 18 routeurs
(`api/routers/*.py`) et tous les modules partagés qu'ils appellent (`api/tenant.py`,
`api/security.py`, `api/corbeille.py`, `api/ressources.py`, `api/fiches_pdf.py`,
`api/composition.py`, `api/stock_produits.py`, `api/entreprise.py`,
`api/valorisation.py`, `api/marge.py`, `api/historique_client.py`,
`api/statistiques.py`, `api/mission_taches.py`, `api/planification_mission.py`) ont été
lus en entier. Le scoping `entreprise_id` s'est révélé déjà systématique et cohérent
partout (`entreprise_id_courante` relu en base à chaque requête, jamais fait confiance au
JWT ; chaque `_get_ou_404` filtre par tenant ; toute référence croisée — `produit_id` dans
une capacité de boîte, `client_id` dans un lieu, `camion_id`/`lieu_id` dans un bloc — est
revalidée à l'écriture, pas seulement protégée par la `FOREIGN KEY`). **Deux vraies
trouvailles, corrigées et testées :**

1. **Une révocation/désactivation ne coupait pas immédiatement l'accès d'un jeton déjà
   émis** — `api/security.py::obtenir_utilisateur_courant` (la dépendance FastAPI derrière
   *tous* les endpoints protégés) ne revalidait `compte_actif`/l'activité de l'entreprise
   qu'au moment de la connexion (`/auth/connexion`, `/auth/lien/{jeton}`), jamais à chaque
   requête suivante. Un compte `EMPLOYE` provisionné révoqué, ou une entreprise entière
   désactivée par l'admin, restait donc pleinement opérant jusqu'à l'expiration naturelle
   du jeton (`jwt_expiration_minutes`, 12h par défaut) — contredisant "révocable à tout
   moment" (voir `parametres_screen.dart` côté Flutter). **Trouvé en lisant, pas en
   supposant** : `test_desactiver_une_entreprise_coupe_l_acces_de_tous_ses_comptes` et
   `test_revoquer_puis_reactiver_un_compte` (déjà existants) ne couvraient en réalité
   qu'une *nouvelle* tentative de connexion, jamais un jeton déjà émis avant l'action.
   Corrigé (`obtenir_utilisateur_courant` revalide désormais les deux à chaque requête,
   même précédent que `entreprise_id_courante`) + deux tests de non-régression ajoutés
   (`test_admin.py::test_desactiver_une_entreprise_invalide_immediatement_les_jetons_deja_emis`,
   `test_comptes_provisionnes.py::test_revoquer_un_compte_invalide_immediatement_son_jeton_deja_emis`)
   qui échouaient avant le correctif et passent après.
2. **Défense en profondeur manquante dans `calculs.py::_deriver_depuis_mission`** — les
   camions/blocs dérivés des tâches d'une mission (calcul lancé depuis une mission) étaient
   relus par `id.in_(...)` sans filtre `entreprise_id`, contrairement au même pattern
   partout ailleurs (ex. `blocs.py::_verifier_references_ou_404`). **Pas exploitable en
   pratique** aujourd'hui (une tâche ne peut référencer qu'un camion/bloc déjà validé du
   même tenant à l'écriture, `taches.py::_appliquer_donnees`/`planification_mission.py`
   vérifiés pour confirmer) mais incohérent avec le principe déjà affirmé ailleurs dans le
   code ("ne jamais faire confiance à la seule FOREIGN KEY") — filtre ajouté par prudence.
3. **Trois endpoints correctement scopés dans le code mais jamais couverts par un test
   d'isolation dédié** — `POST`/`GET /trajets/{id}/frais` (phase 32),
   `GET /clients/{id}/historique` et `PATCH /clients/{id}/statut-relation` (phase 29).
   Trois tests ajoutés (`test_trajets.py::test_isolation_entreprise_sur_les_frais_de_trajet`,
   `test_historique_client.py::test_isolation_entreprise_sur_lhistorique_et_le_statut_relation`)
   — passaient déjà sans changement de code, comblent simplement un trou de couverture
   avant qu'un futur refactor n'y introduise une régression silencieuse. Les autres
   ressources (camions/blocs/produits/boîtes/journées/employés/missions/trajets/arrêts/
   tâches/calculs/clients/lieux/observations/habilitations/indisponibilités) étaient déjà
   couvertes par la suite générique `test_isolation_multi_tenant.py` (phase 24), et
   incidents/pièces-jointes/comptes-provisionnes par leurs propres tests dédiés déjà
   complets (phases 33/34/26) — vérifié avant d'ajouter quoi que ce soit en double.
4. **Revue CORS** : `api/config.py::Settings.cors_origins`/`cors_allow_any_localhost_port`
   — pas de wildcard `*`, origine par défaut restreinte à `localhost`/`127.0.0.1`, les deux
   réglages surchageables par variable d'environnement (`CUBIQQ_CORS_*`). Jugé adéquat en
   l'état, même niveau de maturité que l'avertissement sur le secret JWT par défaut
   (durcissement explicitement différé à un vrai déploiement, aucun n'existant à ce jour) —
   aucun changement de code nécessaire.
5. **Écart de périmètre trouvé en vérifiant le code réel** : `corbeille.py`/`fiches_pdf.py`
   cités dans le périmètre technique de ce doc comme des routeurs à auditer ne sont pas
   des routeurs — `api/corbeille.py` (cascade de mise/sortie de corbeille, partagé) et
   `api/fiches_pdf.py` (génération PDF, appelé par `trajets.py`/`arrets.py`) sont des
   modules partagés sans endpoint propre ; la logique corbeille elle-même est dupliquée
   par ressource dans chaque routeur (`camions.py`, `blocs.py`, etc., pas un fichier dédié).
   Les deux ont bien été lus et audités, juste pas en tant que "routeurs".
6. **369 tests backend au vert** (365 existants + 4 nouveaux), mypy strict et ruff propres.

**Documentation** : les quatre documents cités par le périmètre technique, plus
`vision.md` (cité seulement dans les Tâches d'origine, incohérence de ce doc notée et
corrigée ci-dessus) ont été mis à jour :
- `architecture.md` : schéma de stack refait (deux clients — Flutter mobile worker, web
  manager — au-dessus de la même API/PostgreSQL multi-tenant) ; section AR réécrite
  ("essayée puis retirée" plutôt que "évolution future", l'ancien texte datait d'avant la
  phase 37).
- `product.md` : le modèle conceptuel ne mentionnait **ni Produit/Boîte (phase 17) ni
  Client/Lieu (phase 28)** — ajoutés en entier, avec la note "Produit = ressource de base"
  du 2026-09-17. Section "Utilisateurs cibles" réécrite pour le modèle à trois rôles
  (ADMIN/RESPONSABLE_LOGISTIQUE/EMPLOYE) et le split web/mobile, remplaçant l'ancien
  "employé de quai / responsable logistique" à deux profils sur un seul client.
- `positioning.md` : section "Où en est le produit aujourd'hui" réécrite — référençait
  encore "11 des 13 phases de la roadmap" (la roadmap en compte 40 aujourd'hui) et l'AR
  comme "codée mais désactivée" (elle est retirée). Un bullet de différenciation
  affirmait encore que l'app Flutter est "le point d'entrée principal", devenu faux depuis
  la phase 36 (le web l'est pour le manager) — corrigé.
- `roadmap.md` : déjà à jour (phases 24-40 déjà dans la table des matières et le résumé,
  14/15 déjà marquées "remplacée") — aucun changement nécessaire, vérifié avant de
  conclure plutôt que supposé.
- `vision.md` : retouche légère de la phrase sur l'AR ("évolution future" → "essayée puis
  retirée"), le reste du document reste intentionnellement intemporel (fondation/ambition
  du projet, pas un état d'avancement).

**Roadmap du pivot multi-tenant (phases 24-38) désormais entièrement terminée** — reste la
phase 39 (démo virtuelle commerciale, rédigée mais pas codée) et la phase 40 (déclaration
de perte produit, rédigée mais pas codée) hors du périmètre de ce pivot.
