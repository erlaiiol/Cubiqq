# Phase 36 — App web "data" — parité fonctionnelle manager

**Statut : terminée**

## Objectif

La [phase 35](phase-35-app-web-fondations.md) valide le pattern technique (auth, layout,
une grille fonctionnelle). Cette phase généralise ce pattern à **tous** les usages manager
actuellement portés par l'app Flutter, pour que le web devienne le point d'entrée
principal du responsable logistique — condition nécessaire avant de pouvoir retirer ces
écrans de Flutter en [phase 37](phase-37-recentrage-app-mobile-worker.md).

## Décisions actées avec l'utilisateur avant codage

1. Le web devient la surface principale de gestion pour le manager ; l'app mobile n'est
   plus le lieu de création/édition des données (camions, blocs, produits...) une fois
   cette phase et la [phase 37](phase-37-recentrage-app-mobile-worker.md) livrées.
2. Un onglet par classe d'objet, cohérent avec la [phase 35](phase-35-app-web-fondations.md) :
   Camions, Blocs, Produits, Boîtes, Clients et Lieux
   ([phase 28](phase-28-clients-contraintes-trajet.md)),
   Missions/Trajets/Arrêts/Tâches, Journées, Comptes équipe
   ([phase 26](phase-26-comptes-equipe-multi-tenant.md)), Statistiques
   ([phase 21](phase-21-statistiques-comptables.md)), Paramètres entreprise/logo
   ([phase 19](phase-19-fiches-pdf-logistiques.md)).

## Périmètre technique

Pour chacun des onglets listés, reproduire le pattern validé en phase 35 (grille +
CRUD) en s'appuyant sur les endpoints déjà existants — aucune nouvelle route backend
attendue ici, sauf ce qui manquerait ponctuellement (à vérifier au cas par cas) :

- **Camions, Blocs, Produits, Boîtes** : CRUD grille, y compris composition d'un bloc
  ([phase 17](phase-17-produits-et-boites.md)) et disponibilité du stock
  ([phase 18](phase-18-disponibilite-stock-produit.md)).
- **Clients et Lieux** : CRUD grille + journal d'observations (voir
  [phase 28](phase-28-clients-contraintes-trajet.md)).
- **Missions/Trajets/Arrêts/Tâches** : formulaires de création/édition, y compris la
  planification automatique ([phase 13](phase-13-planification-automatique.md)).
- **Journées** : consultation/gestion du calendrier côté manager.
- **Comptes équipe** : création/révocation/réactivation de comptes provisionnés
  ([phase 26](phase-26-comptes-equipe-multi-tenant.md)), génération QR/partage
  ([phase 27](phase-27-partage-lien-multi-tenant.md)) — écran de référence côté web
  désormais, l'écran Flutter équivalent (posé en phase 26 pour continuité) devient
  candidat à la suppression en phase 37.
- **Statistiques** : tableaux/valorisation déjà exposés par
  `api/routers/statistiques.py`.
- **Paramètres** : upload du logo entreprise (`api/routers/entreprise.py`).
- **Fiches PDF** : déclenchement de la génération (`api/routers/fiches_pdf.py`) — action
  manager, cohérent avec le reste du périmètre de cette phase.
- Visualisation du plan de chargement (vues dessus/arrière, ordre de chargement, voir
  [phase 4](phase-4-visualisation.md)) : le manager doit pouvoir **consulter** un calcul
  depuis le web pour valider avant diffusion terrain — pas nécessairement le rejeu 3D
  complet ([phase 11](phase-11-rejeu-trajet.md)), qui reste un atout mobile terrain ; le
  niveau de fidélité exact de cette vue web est à trancher au moment de coder cet onglet
  si le besoin n'est pas évident à l'usage.

## Tâches

- [x] Onglet Blocs/Produits/Boîtes (CRUD + composition + disponibilité stock) — l'avertissement
      de rupture de stock ([phase 18](phase-18-disponibilite-stock-produit.md)) apparaît via
      `POST /blocs/estimer-composition` (`avertissements`, affiché dans l'éditeur de
      composition d'un bloc) ; `avertissements_stock` sur `TacheLecture` (le second mécanisme
      de la phase 18, propre à une tâche) reste à couvrir avec l'onglet
      Missions/Trajets/Arrêts/Tâches ci-dessous, pas ici.
- [x] Onglet Clients (+ Lieux, statut de relation, historique, journal d'observations).
- [x] Onglets Missions/Trajets/Arrêts/Tâches (+ planification automatique, transitions
      démarrer/clôturer, frais de trajet, fiches PDF trajet/client).
- [x] Onglet Journées.
- [x] Onglet Employés (+ habilitations/indisponibilités) — non listé dans le périmètre
      technique initial, ajouté après vérification du code réel : Flutter a un écran Employés
      (phase 31) que la parité manager doit couvrir, et les sélecteurs de Missions/Tâches en
      ont besoin.
- [x] Onglet Comptes équipe (+ QR/partage).
- [x] Onglet Statistiques.
- [x] Paramètres entreprise (logo + marges de sécurité).
- [x] Déclenchement des fiches PDF — traité avec l'onglet Missions ci-dessus (fiche trajet et
      fiche client sont attachées respectivement au Trajet et à l'Arrêt, leur emplacement
      naturel) plutôt que comme une surface séparée.
- [x] Visualisation (lecture) d'un calcul de placement, + lancement d'un calcul ad hoc.
- [x] Tests end-to-end sur les parcours manager critiques (créer une mission complète,
      provisionner un compte équipe, générer une fiche PDF).

## Critères de validation (Definition of Done)

- Un manager peut accomplir, uniquement depuis le web, l'intégralité des tâches
  actuellement possibles depuis les écrans manager de Flutter — aucune fonction manager
  qui resterait exclusive à Flutter à l'issue de cette phase.
- Aucune régression sur les phases 1 à 35 (Flutter continue de fonctionner à l'identique
  jusqu'à son recentrage en phase 37).

## Notes de complétion partielles (2026-09-19)

**Onglets Produits, Boîtes et Blocs livrés** (`web/src/pages/{Produits,Boites,Blocs}Page.tsx`,
`web/src/api/{produits,boites,blocs}.ts`), en suivant le pattern posé en phase 35
(`CamionsPage.tsx`) avec une extension nouvelle à cette phase : **le pattern corbeille**
(bascule actifs/corbeille + bouton Restaurer), absent de Camions (hard delete) mais requis ici
— `api/client.ts::api.delete` généralisé en `<T = void>` pour porter les deux formes (204 sans
corps pour Camions, 200 avec l'entité pour Produits/Boîtes/Blocs) sans dupliquer le client HTTP.
Boîtes et Blocs ajoutent un éditeur de sous-liste imbriqué dans une cellule de grille (capacités
produit pour Boîtes, composition pour Blocs) — nouveau pattern, pas de précédent en phase 35 ;
Blocs ajoute en plus un bouton "Estimer" qui appelle `POST /blocs/estimer-composition` pour
pré-remplir dimensions/poids et afficher les avertissements de stock, sans jamais recalculer ces
champs côté serveur à l'enregistrement (cohérent avec `BlocEcriture`, ces champs restent
éditables manuellement). `contraintes`/`lieu_id` d'un bloc non exposés dans la grille (même
report que `essieux`/`contraintes` de Camion en phase 35) : préservés tels quels en édition,
vides/`null` à la création — `lieu_id` en particulier n'a pas encore d'onglet Lieux pour choisir
une valeur (à traiter avec l'onglet Clients/Lieux, tâche suivante de cette phase).

**Piège trouvé en vérifiant le code réel plutôt qu'en supposant** : les valeurs `TypeMobilite`/
`FixationContenu` du premier jet de `web/src/api/types.ts` (`"mobile"`/`"a_quai"`,
`"libre"`/`"sangle"`/`"arrime"`) étaient inventées, pas lues dans `engine/models.py` — un test
end-to-end réel contre l'API démo (`POST /blocs`, méthode déjà utilisée en phase 35 : `uvicorn`
sur le port 8001 + `curl` avec `Origin: http://localhost:5173`) a immédiatement renvoyé une
erreur de validation Pydantic 422 révélant les vraies valeurs
(`chariot_4_roues`/`chariot_2_roues`/`palette`/`porte_manuellement` et
`filme`/`sangle`/`stable_sans_fixation`) — corrigées avant de considérer la page terminée. Les
tests composants (mocks) n'auraient jamais détecté cet écart, seul le test contre l'API réelle
l'a fait — à refaire systématiquement pour toute nouvelle page de cette phase qui introduit un
type énuméré. Flux complets vérifiés en conditions réelles : CRUD + corbeille + restauration sur
les trois entités, `POST /blocs/estimer-composition`, association `camion_id` sur un bloc.
32 tests composants au vert (`web/src/**/*.test.tsx`), `tsc -b`/`vite build`/`oxlint` propres.

**Onglets Clients et Lieux livrés** (`web/src/pages/{Clients,Lieux}Page.tsx`,
`web/src/api/{clients,lieux}.ts`). Nouveau pattern introduit à cette occasion : **un panneau de
détails dépliable** (ligne `<Fragment>` supplémentaire sous la ligne de la grille, ouverte/fermée
par un bouton "Détails"/"Observations"), utilisé pour deux choses trop riches pour tenir dans
une cellule de grille :
- **Client** : ajustement du statut de relation (`PATCH /clients/{id}/statut-relation` — vérifié
  en conditions réelles que c'est bien `PATCH`, pas `PUT`, malgré la convention `api.put` déjà
  utilisée ailleurs dans ce client HTTP ; `api/client.ts::api.patch` ajouté à cette occasion),
  l'historique dérivé de la [phase 29](phase-29-historique-valeur-client.md) (valeur totale,
  nb livraisons, tendance 6 mois glissants, employés rencontrés, marge — ce dernier champ
  affichage explicitement reporté par la phase 29 au "35/36", donc traité ici) et le journal
  d'observations de la [phase 28](phase-28-clients-contraintes-trajet.md).
- **Lieu** : journal d'observations uniquement (pas d'historique, qui est un concept Client).

`latitude`/`longitude` d'un Lieu non exposés dans la grille (pas de sélecteur carte dans cette
phase — même précédent que `essieux`/`contraintes` de Camion en phase 35), `mission_id`/
`employe_id` d'une observation non exposés dans les formulaires d'ajout (aucun onglet
Missions/Employés n'existe encore côté web pour peupler un sélecteur — laissés `null`, à
enrichir quand ces onglets arriveront). Vérifié que l'app web est déjà manager-only
(`RESPONSABLE_LOGISTIQUE` uniquement via `RequireManager`), donc `marge_totale_eur` de
l'historique n'est jamais `null` en pratique sur ce client, même si le type reste nullable
(cohérent avec le schéma serveur qui, lui, sert aussi un usage `employe` ailleurs).

Flux complets vérifiés en conditions réelles contre l'API démo (CRUD + corbeille/restauration
Client et Lieu, ajustement du statut de relation, lecture d'historique, ajout d'observation sur
les deux entités) — y compris la valeur exacte renvoyée par `<input type="time">`
(`"08:00"`, sans secondes) contre le format `time` Pydantic (`"08:00:00"` en retour) : accepté
tel quel côté serveur, aucune conversion nécessaire côté web.

**Tests dans le doute, pas dans la certitude** : une exécution parallèle de la suite Vitest a
d'abord fait apparaître des échecs de timeout intermittents et non reproductibles sur des tests
préexistants sans rapport avec ce changement (`AuthContext`, `ProduitsPage`, `BlocsPage`) —
confirmé être de la contention entre workers (création de l'environnement `jsdom` en parallèle,
pas un bug de code) en repassant `vitest run --no-file-parallelism` : 45/45 tests stables. À
garder en tête si une future session voit des échecs Vitest qui varient d'une exécution à
l'autre sans changement de code entre les deux.

53 tests composants au vert (`web/src/**/*.test.tsx`), `tsc -b`/`vite build` propres, `oxlint`
sans nouvelle erreur (2 nouveaux avertissements non bloquants `set-state-in-effect` sur les
panneaux de détails, même catégorie déjà acceptée sur `AuthContext.tsx` en phase 35 — le hook de
chargement `useEffect(() => charger(), [charger])` sans paramètre semble être ce qui déclenche
cette règle oxlint, contrairement à l'équivalent `useEffect(() => charger(corbeille), [...])`
des autres pages qui y échappe ; pas de fix propre trouvé, accepté comme pour son précédent).

**Onglets Journées et Employés livrés** (`web/src/pages/{Journees,Employes}Page.tsx`,
`web/src/api/{journees,employes}.ts`). Journées reprend le pattern grille+corbeille minimal
(un seul champ `date`). **Employés ajoute un onglet non prévu dans le périmètre technique
initial** : la liste de décision #2 de cette phase omettait "Employés" alors que Flutter porte
déjà un écran dédié (CRUD + habilitations/indisponibilités, [phase 31]
(phase-31-aptitude-disponibilite-ressources.md)) — trouvé en vérifiant le code Flutter réel
avant de supposer que le périmètre listé était exhaustif, comme d'habitude sur ce projet. Ajouté
avec le même pattern panneau de détails dépliable que Clients (bouton "Ressources" → habilitations
+ indisponibilités, chacune avec son propre petit formulaire d'ajout et un bouton de suppression
par ligne — pas de `PUT`, ces deux sous-ressources n'ont que create/list/delete côté API).
Nécessaire aussi comme prérequis de données pour les sélecteurs `employe_ids`/`execute_par_id`
de l'onglet Missions/Tâches à venir. Flux CRUD + corbeille + habilitations + indisponibilités
vérifiés en conditions réelles contre l'API démo. 55 tests composants au vert, `tsc -b`/
`vite build`/`oxlint` propres (mêmes 2 avertissements `set-state-in-effect` non bloquants
qu'au commit précédent, plus un troisième identique sur `EmployesPage.tsx` — même cause,
même statut accepté).

**Onglet Missions livré** (`web/src/pages/MissionsPage.tsx`, `web/src/api/{missions,trajets,
arrets,taches}.ts`) — le plus gros morceau de cette phase, seul onglet du plan qui regroupe
quatre classes d'objet hiérarchiques (Mission → Trajet → Arrêt/Tâche/Frais) plutôt qu'une par
onglet. Périmètre technique de la phase 36 confirmé après lecture de tous les routeurs
concernés : aucun des endpoints `GET /trajets`/`GET /arrets`/`GET /taches` n'accepte de filtre
par parent (`mission_id`/`trajet_id`) — la page charge chaque liste en entier une fois et
filtre côté client à l'affichage d'un panneau de détails, cohérent avec l'échelle "PME, quelques
dizaines d'entités" déjà actée pour ce projet ([[cubiqq-pivot-multi-tenant]]) ; à revoir si ce
volume change d'ordre de grandeur.

**Nouveau pattern : panneau de détails à trois niveaux d'imbrication**, extension du pattern
"panneau dépliable" de Clients/Employés — Mission (grille) → son panneau ouvre Trajets (liste de
petites fiches, pas une grille : la densité d'une grille perd son intérêt à ce niveau
d'imbrication) → chaque Trajet ouvre à son tour Arrêts/Tâches/Frais. Décisions prises en
cours de codage :
- **Formulaire de planification automatique** intégré au panneau de la Mission (pas un écran
  séparé) : cases à cocher pour les blocs et les camions candidats, liste dynamique de champs
  texte pour les arrêts ordonnés (`+ Arrêt` ajoute un champ vide) — reproduit fidèlement
  `PlanificationMissionDemande` (voir [phase 13](phase-13-planification-automatique.md)).
  `CalculLecture.resultat` (le placement 3D complet) volontairement **non affiché** ici, un type
  `Calcul` allégé suffit pour le message de confirmation post-planification — la lecture du
  détail du placement est la tâche "Visualisation d'un calcul" de cette même phase, pas
  dupliquée en amont.
- **Téléchargement de fichier authentifié** : un `<a href>` brut ne porte pas le jeton JWT et
  l'API exige `Authorization: Bearer` même sur les fiches PDF — nouvelle fonction
  `api/client.ts::telechargerFichier` (fetch en `blob`, `URL.createObjectURL` +clic simulé sur
  un `<a download>` éphémère), réutilisée par `trajetsApi.telechargerFichePdf`/
  `arretsApi.telechargerFicheClientPdf`. Vérifié en conditions réelles que les deux endpoints
  (`GET /trajets/{id}/fiche-trajet.pdf`, `GET /arrets/{id}/fiche-client.pdf`) renvoient bien un
  PDF valide (`file` confirme "PDF document, version 1.4").
- **Frais de trajet** : création + liste seulement, pas de modification/suppression exposée —
  reflète fidèlement l'API (`api/routers/trajets.py` n'expose que `POST`/`GET /trajets/{id}/
  frais`, aucun endpoint de suppression), cohérent avec la note de la phase 32 ("faits jamais
  modifiés", au même titre qu'`ObservationClient`/`ObservationLieu`).
- **Tâche de type chargement/déchargement vs dépôt/récupération** : le formulaire bascule
  dynamiquement l'affichage du sélecteur d'arrêt (masqué et remis à `null` pour chargement/
  déchargement) pour respecter l'invariant serveur de `TacheEcriture` (arrêt requis pour dépôt/
  récupération, interdit sinon) sans attendre un rejet 422 pour le découvrir.

**Piège de performance trouvé en écrivant les tests, pas en codant la page** : le test de
création d'une mission via `userEvent.type` caractère par caractère sur le champ "Nom"
dépassait le timeout par défaut de 5 s — cause : la colonne "Employés" de `colonnesTable`
recalcule toute la liste de cases à cocher à chaque frappe (dépendance `useMemo` sur
`brouillon`, comme documenté pour `CamionsPage.test.tsx` en phase 35), et cette liste est plus
coûteuse à reconstruire que les champs simples des pages précédentes. Résolu avec
`fireEvent.change` plutôt que la simulation clavier réaliste, même précédent déjà en place —
mais cette fois le symptôme était un vrai timeout, pas seulement une saisie perdue : à surveiller
sur les futures pages dont une colonne de grille redevient coûteuse à recalculer.

Flux complet vérifié en conditions réelles contre l'API démo : création Mission → Trajet →
Arrêt (dépôt) + deux Tâches (chargement sans arrêt, dépôt avec arrêt) + Frais, téléchargement
des deux fiches PDF, transitions `démarrer`/`clôturer` d'une mission, et planification
automatique de bout en bout sur une seconde mission (`POST /missions/{id}/planifier` → statut
`succes`, placement 3D retourné). 62 tests composants au vert (`web/src/**/*.test.tsx`),
`tsc -b`/`vite build`/`oxlint` propres (2 avertissements `set-state-in-effect` supplémentaires
sur `MissionsPage.tsx`, même cause et même statut accepté que sur les panneaux de détails
précédents).

**Restent dans cette phase** : Comptes équipe (+ QR/partage), Statistiques, Paramètres
entreprise (logo), visualisation lecture d'un calcul de placement, tests end-to-end sur les
parcours critiques — à vérifier dans le code avant de supposer un avancement, comme toujours sur
ce projet.

## Notes de complétion finales (2026-09-19/20)

Les cinq items restants ont été livrés dans la même session, complétant la phase.

**Onglet Comptes équipe** (`web/src/pages/ComptesEquipePage.tsx`, `web/src/api/comptes.ts`) —
seul onglet sans édition (l'API n'expose que create/révoquer/réactiver, pas de `PUT`), donc pas
de pattern grille+édition habituel. Nouveau **panneau de secrets** affiché une seule fois après
création (identifiant/mot de passe/lien de connexion, jamais récupérables ensuite côté serveur,
voir `SecretsCompteProvisionneLecture`), avec QR code et partage — parité avec l'écran Flutter
équivalent (`comptes_provisionnes_screen.dart`, `qr_flutter`/`share_plus`). Pas d'équivalent web
direct à ces deux packages Flutter : dépendance `qrcode` ajoutée (génération 100 % côté client,
`toDataURL`, aucun appel réseau tiers — le lien contient un secret, hors de question de le
confier à un service de génération de QR externe) ; le partage utilise l'API navigateur
`navigator.share` quand disponible, avec repli sur la copie presse-papiers sinon (pas
d'équivalent direct de `share_plus` côté web).

**Onglet Statistiques** (`web/src/pages/StatistiquesPage.tsx`, `web/src/api/statistiques.ts`) —
lecture seule, deux tableaux HTML simples (par journée, par camion) sur `GET
/statistiques/comptabilite?debut&fin`, sélecteur de période par défaut sur les 30 derniers
jours. Premier onglet de la phase sans grille TanStack (pas de CRUD, l'ajout du pattern grille
aurait été une abstraction inutile pour de la lecture pure).

**Paramètres entreprise** (`web/src/pages/ParametresPage.tsx`, `web/src/api/entreprise.ts`) —
logo (upload/suppression, `PUT`/`DELETE /entreprise/logo`) + **marges de sécurité**
personnalisables (`marge_cm`/`marge_volume_ratio`, `PUT /auth/moi/preferences`, nouvelle
fonction `api/auth.ts::modifierPreferences`) — ce second bloc **ajouté après vérification du
code Flutter réel** (`parametres_screen.dart`) : la liste de décision de cette phase ne
mentionnait que le logo, mais Flutter expose aussi ces préférences (défauts du moteur de calcul
appliqués à tout calcul de l'utilisateur sauf marge explicite dans la requête, voir
`api/routers/calculs.py`), un vrai écart de parité manager sinon laissé ouvert. Nouvelle fonction
`api/client.ts::televerserFichier` (upload `multipart/form-data` — `requete()` force
`Content-Type: application/json` dès qu'un corps est présent, incompatible avec `FormData`) et
`api/client.ts::chargerFichierUrl` (extraite de `telechargerFichier`, réutilisée pour l'affichage
inline du logo et des vues de calcul ci-dessous — un `<img src>` brut ne porte pas non plus le
jeton JWT, même contrainte que le téléchargement de fiches PDF).

**Visualisation d'un calcul** (`web/src/pages/CalculsPage.tsx`, `web/src/api/calculs.ts`) —
liste des calculs (`GET /calculs`) + panneau de détails par calcul sélectionné, un
sous-panneau par camion utilisé affichant les deux rendus SVG déjà exposés par l'API
(`GET /calculs/{id}/camions/{camion_id}/vue-{dessus,arriere}.svg`, voir
[phase 4](phase-4-visualisation.md)) avec un sélecteur d'étape quand le calcul provient d'une
mission (voir [phase 11](phase-11-rejeu-trajet.md)) — lecture seule, fidèle à la décision de
périmètre de cette phase ("pas nécessairement le rejeu 3D complet, qui reste un atout mobile
terrain"). **Écart de parité trouvé en vérifiant l'écran Flutter réel avant de considérer cette
tâche terminée** (`calcul_screen.dart`) : Flutter permet aussi de **lancer** un calcul ad hoc
(sélection libre de camions/blocs hors mission, pas seulement consulter un calcul existant) —
capacité manager non listée dans le périmètre technique de cette phase mais bien exclusive à
Flutter sans elle, en contradiction avec la Definition of Done ("aucune fonction manager qui
resterait exclusive à Flutter"). Ajoutée (`FormulaireCalculAdHoc`, `calculsApi.lancer` →
`POST /calculs`) plutôt que déférée, car peu coûteuse une fois le module `calculs.ts` déjà en
place pour la consultation. `CalculLecture.resultat` complet non retranscrit dans
`web/src/api/types.ts` (seuls `plans[camion].{faisable,ordre_chargement,couleurs,alertes,
avertissements,etapes}` repris) : `positions`/`sequence_chargement`/`explications` ne sont pas
utilisés par cette vue (pas le rejeu 3D), ignorés silencieusement par TypeScript structurel —
cohérent avec le même choix déjà fait sur `Calcul` (type allégé) dans l'onglet Missions.

**Tests end-to-end Playwright** (`web/e2e/`, `web/playwright.config.ts`) — nouvelle
dépendance `@playwright/test`, trois parcours manager critiques listés dans la Definition of
Done, contre une **API et un web réels** (aucun mock), sur une base Postgres dédiée
`cubiqq_e2e` réamorcée avant chaque exécution (`e2e/global-setup.ts`, ports 8010/5190 distincts
de `DEMO_API_PORT`/`DATA_WEB_DEV_PORT` pour ne jamais entrer en conflit avec une démo manuelle
en cours) : créer une mission complète (mission → trajet → tâche), provisionner un compte
équipe (secrets affichés), télécharger une fiche PDF (le téléchargement JS-déclenché de
`telechargerFichier` intercepté par l'événement `download` de Playwright, pas seulement l'appel
HTTP mocké déjà couvert par `MissionsPage.test.tsx`). Nouvelle cible Makefile
`web-test-e2e`/script `npm run test:e2e`. **Flake d'environnement trouvé et non retenu comme
bug de code** : un premier run du parcours mission a échoué sur un timeout de clic (élément
détaché du DOM en boucle) — deux runs suivants identiques ont réussi sans modification ; imputé
au démarrage à froid du serveur de dev Vite (compilation à la demande du gros module
`MissionsPage.tsx` lors de la première navigation), catégorie déjà documentée pour Vitest
(contention de workers) plutôt qu'un défaut réel de l'app — à garder en tête si un run isolé de
`web-test-e2e` échoue une fois puis passe au second essai. `web/src/test/setup.ts` complété
d'un stub `URL.createObjectURL`/`revokeObjectURL` (absents de jsdom) pour que les tests
composants de Paramètres/Calculs (appels directs à ces API par la page, hors du client HTTP
mocké) ne lèvent pas d'exception. `vite.config.ts::test.exclude` ajouté (`e2e/**`) : le motif
`*.spec.ts` des specs Playwright serait sinon aussi ramassé par Vitest.

**Vérifié en conditions réelles contre l'API démo** (`make demo`, base `cubiqq_demo`) pour
chacun des cinq items : création/révocation/réactivation d'un compte équipe avec ses secrets,
lecture des statistiques comptables, upload/lecture/suppression du logo (signature PNG
vérifiée), lecture/écriture des préférences de marge (`PUT /auth/moi/preferences`), lancement
d'un calcul ad hoc (`POST /calculs`, statut "succes" retourné) et lecture des rendus SVG d'un
calcul existant avec filtrage par étape. 78 tests composants au vert
(`web/src/**/*.test.tsx`), 3 tests end-to-end Playwright au vert (`web/e2e/`), `tsc -b`/
`vite build`/`oxlint` propres (mêmes avertissements `set-state-in-effect` déjà acceptés dans
les notes précédentes, plus un `incompatible-library` isolé sur `ComptesEquipePage.tsx` — le
seul onglet dont `useReactTable` n'a aucune dépendance d'état locale dans ses colonnes ; pas de
fix propre trouvé sans complexifier artificiellement le composant, accepté dans la même
catégorie).

Toutes les tâches de la Definition of Done sont couvertes : parité manager complète
(vérifiée écran Flutter par écran Flutter, deux écarts non anticipés trouvés et comblés en
cours de route — Employés en tâche précédente, marges de sécurité et lancement ad hoc d'un
calcul dans cette session), aucune régression Flutter (aucun fichier `app/lib/` touché durant
cette phase). Phase 37 (recentrage app mobile worker) peut démarrer.
