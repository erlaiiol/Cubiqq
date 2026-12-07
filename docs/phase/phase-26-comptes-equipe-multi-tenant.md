# Phase 26 — Comptes équipe provisionnés (multi-tenant)

**Statut : terminée — remplace [phase 14](phase-14-comptes-employe-a-la-volee.md)**

## Objectif

Les [phases 14](phase-14-comptes-employe-a-la-volee.md) et
[15](phase-15-partage-lien-connexion.md) posaient déjà le besoin (comptes `employe`
provisionnés à la volée par un responsable logistique, lien réutilisable, QR/partage) dans
un monde encore mono-entreprise. Cette phase reprend **exactement les mêmes décisions
produit**, avec un seul changement structurel mais critique : un manager ne peut
provisionner que des comptes rattachés à **sa propre entreprise**
([phase 24](phase-24-multi-tenant-fondations.md)), jamais à une autre — contrôlé
côté serveur, jamais déduit d'une valeur transmise par le client.

Cette phase remplace la phase 14 (non codée) ; la phase 14 reste dans l'historique du
dépôt pour tracer les décisions déjà actées, dont la plupart sont reprises ici telles
quelles.

## Décisions actées avec l'utilisateur avant codage

Reprises de la phase 14, confirmées dans ce contexte multi-tenant :

1. **Rôle toujours `EMPLOYE`**, jamais `RESPONSABLE_LOGISTIQUE` ni `ADMIN`. Un manager ne
   peut provisionner que des comptes en lecture seule de sa propre entreprise.
2. **Lien de connexion réutilisable**, jeton haute entropie stocké **haché** (jamais en
   clair) — même rigueur qu'un mot de passe.
3. **Double mécanisme de cycle de vie** : révocation manuelle à tout moment **et**
   expiration automatique (durée choisie à la création) — le premier des deux événements
   atteints coupe l'accès.
4. **Employé permanent vs intérimaire = même rôle**, la distinction se fait uniquement par
   la **durée d'expiration** choisie à la création (ex. 1 jour pour un intérimaire d'un
   jour, 90 jours pour un poste régulier) — pas de nouveau rôle ni de champ "type de
   contrat" (décision confirmée explicitement pour cette phase).
5. **Aucune adresse email réelle requise** — identifiant/mot de passe synthétiques générés
   aléatoirement.
6. **Libellé libre optionnel** pour distinguer plusieurs comptes provisionnés en parallèle.
7. *(Nouveau vs phase 14)* `entreprise_id` du compte créé = `entreprise_id` du manager
   authentifié qui le crée — jamais un paramètre accepté depuis le client.

## Périmètre technique

- `api/models.py::Utilisateur` : champs `libelle`, `provisionne_par_id` (FK
  `Utilisateur`), `jeton_connexion_hache`, `expire_le`, `revoque_le` — identiques à ce que
  décrivait la phase 14, portés désormais par un `Utilisateur` déjà `entreprise_id`-scopé
  depuis la phase 24.
- Migration Alembic dédiée (si non déjà incluse dans la migration de la phase 24).
- `api/security.py` : génération identifiant/mot de passe/jeton aléatoires (`secrets`
  stdlib), réutilisation de `hacher_mot_de_passe`/`verifier_mot_de_passe` pour le jeton.
- Nouveau routeur `api/routers/comptes_provisionnes.py` :
  - `POST /comptes-provisionnes` (réservé `RESPONSABLE_LOGISTIQUE`) : crée le compte dans
    l'entreprise du manager authentifié, renvoie **une seule fois** email/mot de
    passe/lien en clair.
  - `GET /comptes-provisionnes` (réservé `RESPONSABLE_LOGISTIQUE`) : liste scopée à
    l'entreprise du manager — libellé, statut, dates — jamais le secret en clair.
  - `POST /comptes-provisionnes/{id}/revoquer` et `/reactiver`, scopés de la même façon
    (404 si le compte appartient à une autre entreprise, pas 403).
- `api/routers/auth.py` : `POST /auth/lien/{jeton}`, public, renvoie un JWT incluant le
  `entreprise_id` du compte provisionné (voir phase 24). `/auth/connexion` rejette lui
  aussi un compte révoqué/expiré (garde-fou partagé, comme en phase 14).
- Flutter : écran "Comptes de l'équipe" (liste + création + révocation/réactivation),
  réservé aux comptes `RESPONSABLE_LOGISTIQUE` — porté ici pour continuité de démo tant
  que l'app web ([phase 35](phase-35-app-web-fondations.md)) n'existe pas encore ; sa
  version définitive/complète est prévue côté web en
  [phase 36](phase-36-app-web-parite-manager.md), voir la note d'arbitrage dans cette
  phase.
- Deep link (universal link iOS / app link Android, ou schéma `cubiqq://lien/<jeton>`)
  intercepté par l'app pour appeler `/auth/lien/{jeton}`.

## Tâches

- [x] Champs `Utilisateur` (`libelle`, `provisionne_par_id`, `jeton_connexion_hache`,
      `expire_le`, `revoque_le`).
- [x] Génération aléatoire email/mot de passe/jeton.
- [x] `POST/GET /comptes-provisionnes`, `/revoquer`, `/reactiver` — scopés entreprise.
- [x] `POST /auth/lien/{jeton}` ; garde-fou révoqué/expiré partagé avec `/auth/connexion`.
- [x] Deep link (iOS/Android) et interception côté app Flutter.
- [x] Écran "Comptes de l'équipe" Flutter (liste, création, révocation/réactivation).
- [x] Tests backend (génération, expiration, révocation/réactivation, garde-fous de rôle
      **et** d'entreprise, non-rejouabilité du secret en clair) et Flutter.

## Critères de validation (Definition of Done)

- Un manager crée un compte `employe` depuis l'app, rattaché automatiquement à sa propre
  entreprise ; impossible d'obtenir le rôle `RESPONSABLE_LOGISTIQUE`/`ADMIN` ou de le
  rattacher à une autre entreprise, y compris en manipulant la requête.
- Le lien de connexion permet une connexion complète et répétée tant que le compte n'est
  ni révoqué ni expiré ; échec clair (401) après révocation/expiration, sur les deux voies.
- Le mot de passe et le jeton ne sont jamais récupérables en clair après la création.
- La liste des comptes provisionnés est visible/gérable uniquement par le manager de la
  même entreprise — jamais par un manager d'une autre entreprise ni par un `employe`.
- Aucune régression sur les phases 1 à 25.

## Notes de complétion (2026-09-17)

Codée conformément au périmètre technique décrit ci-dessus, sans écart de schéma.

- Backend : champs `Utilisateur` + migration Alembic dédiée (`52b87eeeca58`, autogénérée
  puis FK nommée explicitement `fk_utilisateurs_provisionne_par_id_utilisateurs` pour
  rester cohérent avec le style des migrations précédentes) ; `api/security.py::
  generer_jeton_connexion`/`compte_actif` (ce dernier réutilisé par `/auth/connexion` **et**
  `/auth/lien/{jeton}`, un seul endroit décide du garde-fou révoqué/expiré) ; routeur
  `api/routers/comptes_provisionnes.py`. 32 tests dédiés
  (`api/tests/test_comptes_provisionnes.py`), 251 tests backend au total, aucune régression.
- Point d'implémentation notable : `jeton_connexion_hache` est haché avec
  `hacher_mot_de_passe` (bcrypt salé), donc non indexable par égalité directe en base —
  `/auth/lien/{jeton}` balaie les comptes ayant un jeton non nul et vérifie chacun avec
  `verifier_mot_de_passe` jusqu'à trouver une correspondance. Accepté tel quel : le nombre de
  comptes provisionnés par entreprise reste de l'ordre de quelques dizaines dans le contexte
  visé (PME), pas un facteur de risque de performance à ce stade.
- Flutter : écran `ComptesProvisionnesScreen` (liste, création avec choix de durée par
  puces 1/7/30/90 jours, affichage unique des secrets avec copie presse-papiers,
  révocation/réactivation), accessible depuis `ParametresScreen` (même principe que
  Statistiques — pas d'onglet dédié). 4 tests widgets dédiés
  (`test/comptes_provisionnes_screen_test.dart`).
- Deep link : schéma personnalisé `cubiqq://lien/<jeton>` retenu plutôt qu'un lien universel
  iOS/app link Android — aucun domaine réel n'héberge ce projet à ce jour (cohérent avec la
  flexibilité laissée par le périmètre technique ci-dessus), un lien universel exigerait un
  fichier `apple-app-site-association`/`assetlinks.json` hébergé sur un domaine que Cubiqq ne
  possède pas encore. Intercepté via le paquet `app_links` dans `main.dart`
  (`_RacineAppState`), avec les déclarations natives correspondantes
  (`AndroidManifest.xml` : intent-filter `VIEW`/`BROWSABLE` sur le scheme `cubiqq`/host
  `lien` ; `Info.plist` : `CFBundleURLTypes`). Le comportement natif du deep link (ouverture
  effective de l'app depuis un lien externe) n'a pas pu être vérifié en conditions réelles
  dans cet environnement de développement (pas d'émulateur/simulateur lancé) — seule la
  logique applicative (`_traiterLien`, `AuthProvider.connecterParLien`) est couverte par les
  tests automatisés ; à vérifier manuellement sur un appareil avant mise à disposition réelle
  aux employés, conformément à la revue de sécurité explicite exigée par
  development-rules.md.
- Écart volontaire vs le fil "Périmètre technique" : celui-ci ne précisait pas où placer
  l'entrée de navigation vers l'écran "Comptes de l'équipe" — choix fait de suivre le même
  principe que Statistiques/Employés/Journées (écran secondaire accessible depuis un écran
  existant, pas un nouvel onglet de `HomeShell`), cohérent avec le commentaire de
  `home_shell.dart`.
