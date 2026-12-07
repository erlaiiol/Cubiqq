# Phase 41 — Capture terrain et validation manager par pointeur QR

**Statut : terminée (code trouvé déjà livré le 2026-09-20 lors de l'exécution de la
[phase 39](phase-39-demo-virtuelle-commerciale.md), sans que les cases ci-dessous ni cette section
n'aient été mises à jour à l'époque — corrigé ici après vérification, voir "Notes de
complétion").**

## Objectif

Le 2026-09-20, en tranchant le point laissé ouvert par la phase 39 (qui saisit l'observation
client à l'étape 6 : mobile ou web), l'utilisateur a posé un principe plus large que ce point
précis : **toute donnée capturée sur le terrain par un compte `EMPLOYE`** — pas seulement
l'observation client, mais aussi le journal d'incidents opérationnels
([phase 34](phase-34-journal-incidents-operationnels.md), déjà codée) et la future déclaration de
perte ([phase 40](phase-40-declaration-perte-produit.md), pas encore codée) — **doit transiter par
un statut brouillon avant de produire un effet**, et sa validation par le manager doit pouvoir être
accélérée par un **QR code affiché sur le mobile de l'employé au retour à l'entrepôt et scanné
depuis le web manager**.

Citation de l'utilisateur (2026-09-20) : *"la qualité de toute information passe par le manager qui
est le garant de la validité des informations [...] c'est lui qui détient le mandat sur la
validité du tout."*

Cette phase généralise donc le workflow `DECLAREE`/`VALIDEE`/`REJETEE` déjà acté en phase 40 aux
deux journaux d'observation/incident existants, et ajoute le mécanisme de QR-pointeur qui sert les
quatre entités (Observation Client, Observation Lieu, Incident Opérationnel, Déclaration de Perte)
de façon uniforme.

## Vérification préalable de l'état du code (2026-09-20, avant rédaction de cette phase)

- **`ObservationClientORM`/`ObservationLieuORM`/`IncidentOperationnelORM` n'ont aujourd'hui aucun
  champ de statut.** Les deux premiers sont conçus comme des faits immuables (pas de `modifie_le`,
  pas de corbeille) ; seul `IncidentOperationnelORM` a déjà `supprime_le`/`modifie_le` (corbeille
  standard, phase 34, terminée) — **axe orthogonal** au futur statut brouillon/validé, à ne pas
  fusionner : un incident `REJETEE` doit rester consultable comme trace (même règle que
  `DeclarationPerte`, décision 4 de la phase 40), la corbeille reste réservée à une suppression
  volontaire d'un incident déjà traité.
- **Aucun accès en écriture `EMPLOYE` n'existe nulle part dans le projet à ce jour.** Les
  endpoints de création des trois entités concernées sont aujourd'hui verrouillés à
  `RESPONSABLE_LOGISTIQUE` uniquement (`api/routers/clients.py:36`, `lieux.py:32`,
  `incidents.py:39`). La phase 40 devait être la première brèche ; cette phase sera donc la
  deuxième et la troisième, pas une extension d'un pattern déjà en place.
- **Aucune table de lot/batch n'existe**, et aucune file d'attente hors-ligne côté mobile
  (`app/pubspec.yaml` ne contient ni `sqflite`, ni `hive`, ni `drift`, ni `connectivity_plus`) —
  le mobile appelle l'API en direct dès qu'il a du réseau, il n'y a pas de synchronisation
  différée à construire. `Trajet.id` est la clé de groupement naturelle la plus fine déjà
  disponible sans nouvelle table (une tournée physique = un trajet).
- **Contradiction avec la phase 37, terminée le jour même (2026-09-20).** Cette phase vient de
  retirer tous les écrans mobiles de saisie/génération QR (dont `qr_flutter`, `image_picker`) au
  nom d'un mobile recentré en stricte consultation. L'utilisateur a explicitement tranché : ce
  n'est **pas** un retour en arrière sur ce recentrage (l'employé ne récupère aucun écran manager,
  aucun CRUD complet), mais l'ouverture d'une **capacité de saisie terrain qui n'existait pas
  avant** — `qr_flutter` doit être réintroduit, uniquement pour l'affichage (pas la lecture) du QR
  pointeur.
- **Web** : génération QR déjà en place (`qrcode` côté npm, pattern dans
  `web/src/pages/ComptesEquipePage.tsx`), directement réutilisable côté serveur... mais ici c'est
  le **mobile** qui doit afficher le QR (l'employé) et le **web** qui doit le **lire** (le
  manager) — sens inverse du seul usage QR existant à ce jour (phase 26/27, lien de connexion
  encodé côté serveur, affiché côté web, scanné côté mobile). **Aucune librairie de lecture QR par
  webcam n'existe côté web** — à ajouter.

## Décisions actées avec l'utilisateur avant codage

1. **Principe général, pas un cas particulier de la phase 39.** S'applique aux trois entités
   citées ci-dessus (Observation Client, Observation Lieu, Incident Opérationnel) en plus de la
   Déclaration de Perte (phase 40) — pas seulement à l'observation de l'étape 6 du parcours de
   démo.
2. **Le QR est un pointeur, jamais un transport de données.** Les données elles-mêmes transitent
   déjà par l'API dès que le mobile de l'employé retrouve du réseau (au retour à l'entrepôt),
   écrites en base avec un statut `DECLAREE` (aucun effet sur stock/marge/historique manager tant
   que non validées) — exactement le même principe que la phase 40. Le QR encode uniquement un
   identifiant de trajet (`trajet_id`), affiché sur le mobile de l'employé à la clôture du trajet
   ; le manager le scanne depuis le web pour ouvrir directement l'écran "à valider" filtré sur ce
   trajet, sans avoir à le rechercher manuellement. Aucune nouvelle table de lot : `Trajet.id`
   sert de clé de groupement.
3. **Réouverture ciblée du mobile, pas un retour en arrière sur la phase 37.** Un nouvel écran de
   saisie terrain (observation catégorisée sur le client/lieu de l'arrêt en cours, incident
   catégorisé) accessible au rôle `EMPLOYE`, plus la réintroduction de `qr_flutter` pour
   l'affichage (uniquement) du QR pointeur à la clôture du trajet. L'employé ne récupère aucun
   écran manager existant (pas de CRUD Camions/Blocs/Produits, etc.).
4. **Vocabulaire de statut réutilisé de la phase 40** (`DECLAREE`/`VALIDEE`/`REJETEE`), plutôt
   qu'un nouveau couple `BROUILLON`/`VALIDE` — cohérence terminologique entre les quatre entités
   désormais concernées par ce workflow.
5. **Une saisie manager directe n'est jamais mise en attente d'elle-même.** Une observation ou un
   incident créé directement par un `RESPONSABLE_LOGISTIQUE` (comme aujourd'hui) est créé
   `VALIDEE` d'emblée — le statut `DECLAREE` s'applique seulement à une saisie d'origine
   `EMPLOYE`. Sans cette règle, le retrofit dégraderait un usage manager déjà en production
   (phase 34, terminée) en lui imposant une auto-validation superflue.
6. **`api/marge.py` ne compte que les incidents `VALIDEE`** dans `cout_incidents_trajet`/
   `cout_incidents_mission_directs` — une capture `DECLAREE` n'affecte pas encore la marge, une
   capture `REJETEE` ne l'affecte jamais. Extension du filtre déjà en place, même principe que la
   phase 40 pour les pertes.
7. **Modifiable tant que `DECLAREE`** (l'auteur ou un manager), gelé une fois `VALIDEE`/
   `REJETEE` — même règle que la décision 8 de la phase 40. Pour `IncidentOperationnelORM`, cette
   règle s'ajoute au comportement déjà existant (édition/corbeille manager) sans le retirer : un
   incident `VALIDEE` reste éditable par un manager comme aujourd'hui (phase 34, terminée), la
   contrainte "gelé" ne s'applique qu'à re-basculer son statut, pas à son contenu.

## Point restant à confirmer avant codage (proposé par défaut)

*Cohérent avec la pratique déjà suivie en phase 28/40 : ce qui suit est une proposition par défaut
compte tenu des décisions actées ci-dessus et de l'état réel du code, à corriger avant/pendant le
codage si un usage terrain concret la contredit.*

- **Granularité de rattachement d'`ObservationClient`/`ObservationLieu` à un trajet.** Ces deux
  entités ne portent aujourd'hui qu'un `mission_id` nullable (pas de `trajet_id`/`tache_id`) — une
  mission pouvant contenir plusieurs trajets, ce n'est pas assez fin pour que le QR-pointeur (qui
  encode un `trajet_id`) retrouve précisément "les observations en attente pour ce trajet".
  Proposition : ajouter un `tache_id` nullable (FK `Tache`, même véhicule que
  `Tache.execute_par_id` posé en phase 29), renseigné automatiquement côté serveur par le nouvel
  endpoint de saisie terrain (l'employé saisit toujours depuis le contexte d'une tâche/d'un
  arrêt) ; le trajet se retrouve alors via `Tache.trajet_id`. `mission_id` reste tel quel pour les
  saisies manager (qui n'ont pas forcément de tâche/trajet précis en tête).
- **Librairie de lecture QR côté web** : aucune n'existe aujourd'hui. Une librairie de scan par
  webcam maintenue et légère (ex. `html5-qrcode` ou équivalent) sera choisie au moment du codage,
  après vérification de compatibilité avec la stack Vite/React déjà en place.

## Périmètre technique

- `api/models.py` : ajout sur `ObservationClientORM`/`ObservationLieuORM`/
  `IncidentOperationnelORM` de `statut` (enum `DECLAREE`/`VALIDEE`/`REJETEE`, défaut `VALIDEE`
  pour compatibilité des lignes déjà existantes), `valide_par_id` (FK `Utilisateur`, nullable),
  `valide_le` (nullable), `commentaire_rejet` (nullable) — mêmes noms de champs que
  `DeclarationPerteORM` (phase 40) pour cohérence. Ajout du `tache_id` nullable évoqué ci-dessus
  sur Observation Client/Lieu (à confirmer).
- Migrations Alembic (colonnes + enum), même schéma que les migrations de la phase 34/40 ; les
  lignes existantes sont backfillées à `VALIDEE` (elles ont toutes été créées par un manager avant
  cette phase).
- `api/routers/clients.py`/`lieux.py`/`incidents.py` : ouverture de `POST .../observations` et
  `POST /incidents` au rôle `EMPLOYE` en plus de `RESPONSABLE_LOGISTIQUE` (statut `DECLAREE` si
  auteur `EMPLOYE`, `VALIDEE` si auteur `RESPONSABLE_LOGISTIQUE`, cf. décision 5) ; nouveaux
  endpoints `POST .../{id}/valider` et `POST .../{id}/rejeter` réservés à
  `RESPONSABLE_LOGISTIQUE` (même pattern que `declarations_perte.py`, phase 40) ; `GET` filtrable
  par `statut`/`trajet_id`.
- Nouvel endpoint `GET /trajets/{id}/a-valider` (ou équivalent) : agrège en une seule réponse les
  Observations Client/Lieu, Incidents et Déclarations de Perte en statut `DECLAREE` rattachés à ce
  trajet (via `tache_id`/`trajet_id` selon l'entité) — c'est l'écran ouvert par le scan du QR.
- `api/marge.py` : filtre `statut == VALIDEE` ajouté à `cout_incidents_trajet`/
  `cout_incidents_mission_directs` (et symétriquement aux futures fonctions `cout_pertes_*` de la
  phase 40 si celle-ci n'est pas encore codée à ce moment-là).
- Flutter (`app/`) : réintroduction de `qr_flutter` (retiré phase 37) ; nouvel écran de saisie
  terrain (observation/incident) accessible depuis le contexte d'une tâche/d'un arrêt, réservé au
  rôle `EMPLOYE` ; affichage du QR (encodant `trajet_id`) à la clôture du trajet.
- Web (`web/`) : nouveau composant de lecture QR (webcam) ; écran "À valider" (résultat du scan ou
  accessible directement par sélection manuelle du trajet, pour l'usage sans caméra) listant les
  captures `DECLAREE` du trajet avec actions Valider/Rejeter par ligne.

## Tâches

- [x] Confirmer avec l'utilisateur le point de granularité (`tache_id` sur Observation Client/
      Lieu) et le choix de librairie de scan QR avant de coder.
- [x] Migration : statut + champs de validation sur les trois entités existantes (backfill
      `VALIDEE`).
- [x] `api/routers/clients.py`/`lieux.py`/`incidents.py` : accès `EMPLOYE` en création, endpoints
      valider/rejeter.
- [x] `GET /trajets/{id}/a-valider` (agrégation des quatre types de capture en attente).
- [x] `api/marge.py` : filtre `statut == VALIDEE`.
- [x] Flutter : réintroduction `qr_flutter`, écran de saisie terrain, affichage QR à la clôture.
- [x] Web : composant de scan QR, écran "À valider".
- [x] Tests (workflow déclaration/validation/rejet sur les trois entités, garde-fous de rôle,
      isolation entreprise, non-effet sur la marge tant que non validé, agrégation par trajet).

## Notes de complétion

Code trouvé déjà présent et fonctionnel lors de l'exécution de la
[phase 39](phase-39-demo-virtuelle-commerciale.md) (2026-09-20) : migration
`bb12915f0b80_capture_terrain_observations_incidents_...` (statut + validation sur les quatre
entités), `api/routers/clients.py`/`lieux.py` avec `_peut_creer_capture` (rôle `EMPLOYE`) et les
endpoints `valider`/`rejeter` par observation, `GET /trajets/{id}/a-valider` agrégeant les quatre
types de capture (`api/routers/trajets.py`), filtre `statut == StatutValidationTerrain.VALIDEE`
appliqué dans `api/marge.py` (`cout_incidents_trajet`/`cout_incidents_mission_directs`/
`cout_pertes_trajet`/`cout_pertes_mission_directes`), `qr_flutter` réintroduit dans
`app/pubspec.yaml` avec `app/lib/screens/trajet_qr_screen.dart` (affichage) et
`app/lib/screens/capture_terrain_form_screen.dart` (saisie), `web/src/components/ScannerQr.tsx` et
`web/src/pages/AValiderPage.tsx` (scan + sélection manuelle du trajet, garde-fou "sans caméra"
prévu par la décision 2 bien présent). Vérifié par l'exécution réelle des suites de tests
plutôt que supposé : `api/tests/test_incidents.py`/`test_trajets.py` (pytest, verts), les tests
Flutter dédiés (`capture_terrain_form_screen_test.dart`, `capture_terrain_provider_test.dart`,
tous verts) et `AValiderPage.test.tsx`/`ScannerQr.test.tsx` (vitest, verts). Comme pour la
[phase 40](phase-40-declaration-perte-produit.md), cette section et les cases ci-dessus
n'avaient pas été mises à jour au moment où le code a été livré (session antérieure non
documentée ici) ; corrigé après vérification.

## Critères de validation (Definition of Done)

- Un compte `EMPLOYE` peut créer une observation client/lieu ou un incident depuis le mobile,
  sans effet sur la marge/l'historique manager tant que non validé.
- Un `RESPONSABLE_LOGISTIQUE` peut valider ou rejeter chacune de ces captures ; la validation
  produit l'effet correspondant (marge pour un incident chiffré), le rejet n'a aucun effet et
  reste consultable.
- Le QR affiché sur le mobile à la clôture d'un trajet, scanné depuis le web, ouvre directement
  l'écran listant toutes les captures en attente pour ce trajet (les quatre types confondus, y
  compris les déclarations de perte si la phase 40 est codée).
- Une saisie manager directe (comme aujourd'hui) n'est jamais bloquée par une étape de
  validation superflue.
- Isolation entreprise vérifiée.
- Aucune régression sur les phases 1 à 40 (dont la corbeille existante d'`IncidentOperationnel`,
  qui doit rester fonctionnelle et distincte du nouveau statut).
