# Phase 25 — API admin (gestion des entreprises clientes)

**Statut : terminée**

## Objectif

La [phase 24](phase-24-multi-tenant-fondations.md) pose l'isolation multi-tenant mais ne
donne aucun moyen de créer une nouvelle entreprise cliente autrement qu'à la main en base.
Cette phase donne à l'admin (rôle `ADMIN`, toi en pratique) un moyen fiable de créer,
lister et activer/désactiver des entreprises clientes et leur tout premier compte manager
— sans jamais pouvoir, ni lui ni personne, créer un compte à privilèges étendus par un
autre chemin que celui-ci (principe de moindre privilège déjà posé en
[phase 12](phase-12-securite-fiabilite.md), maintenant décliné au niveau entreprise).

## Décisions actées avec l'utilisateur avant codage

1. **Pas d'interface web admin dédiée à ce stade** — un seul opérateur (toi), une API
   réservée `ADMIN` suffit ; un écran minimal ne sera envisagé que si la fréquence de
   création d'entreprises le justifie. Décision à revisiter honnêtement si elle s'avère
   fausse à l'usage (cohérent avec la philosophie de la [phase 9](phase-9-optimisations-avancees.md) :
   ne pas anticiper sans besoin démontré).
2. Créer une entreprise crée dans la foulée son premier compte `RESPONSABLE_LOGISTIQUE`
   (identifiant/mot de passe générés aléatoirement, remis **une seule fois** en clair dans
   la réponse — même rigueur que le mécanisme déjà décidé en
   [phase 14](phase-14-comptes-employe-a-la-volee.md) pour les comptes provisionnés).
3. Désactiver une entreprise coupe l'accès de **tous** ses comptes (le manager et tous les
   employés provisionnés) sans supprimer aucune donnée — un garde-fou au niveau entreprise,
   au-dessus du garde-fou déjà existant par compte individuel (révoqué/expiré).

## Périmètre technique

- Nouveau routeur `api/routers/admin.py`, entièrement réservé au rôle `ADMIN` :
  - `POST /admin/entreprises` : crée l'entreprise + son premier compte
    `RESPONSABLE_LOGISTIQUE`, renvoie nom de l'entreprise + identifiant/mot de passe en
    clair (une seule fois, jamais rejouable ensuite).
  - `GET /admin/entreprises` : liste (nom, statut actif/inactif, date de création, nombre
    de comptes).
  - `POST /admin/entreprises/{id}/desactiver` et `/reactiver`.
- `api/routers/auth.py` : `/auth/connexion` et `/auth/lien/{jeton}` rejettent (401) toute
  tentative de connexion d'un compte dont l'entreprise est désactivée — garde-fou vérifié
  en plus (pas à la place) du garde-fou déjà existant par compte (révoqué/expiré, posé en
  phase 14/26).
- Génération identifiant/mot de passe : réutilisation directe des fonctions déjà prévues
  pour les comptes provisionnés (`api/security.py`, voir
  [phase 14](phase-14-comptes-employe-a-la-volee.md)) — pas de nouveau mécanisme.

## Tâches

- [x] `POST/GET /admin/entreprises`.
- [x] `POST /admin/entreprises/{id}/desactiver`, `/reactiver`.
- [x] Garde-fou entreprise désactivée sur `/auth/connexion` (`/auth/lien/{jeton}` n'existe
      pas encore, voir Notes de complétion).
- [x] Tests (création, non-rejouabilité du mot de passe en clair, garde-fous de rôle,
      désactivation coupant l'accès de tous les comptes de l'entreprise).

## Critères de validation (Definition of Done)

- Seul un compte `ADMIN` peut créer/lister/désactiver une entreprise ; un
  `RESPONSABLE_LOGISTIQUE` ou `EMPLOYE` qui tente d'appeler ces routes reçoit 403, y
  compris en manipulant directement la requête.
- Le mot de passe du premier compte manager n'est jamais récupérable en clair après la
  création initiale.
- Désactiver une entreprise bloque immédiatement la connexion de tous ses comptes
  (manager et employés), sur les deux voies de connexion.
- Aucune régression sur les phases 1 à 24.

## Notes de complétion (2026-09-17)

- **Aucune migration nécessaire** : `EntrepriseORM.actif` (phase 24) et `Utilisateur`
  (email/mot de passe haché/rôle/`entreprise_id`, phase 24) portaient déjà tous les champs
  requis par cette phase.
- **Une seule voie de connexion à garder aujourd'hui, pas deux** : le garde-fou entreprise
  désactivée est posé sur `/auth/connexion` (`api/routers/auth.py::connecter`). La doc
  initiale de cette phase supposait `/auth/lien/{jeton}` déjà existant (référence à la
  phase 14) — vérification du code réel avant codage (voir
  [[cubiqq-pivot-multi-tenant]]) : cet endpoint n'a jamais été codé, la phase 14 n'étant
  qu'un plan documenté remplacé par la phase 26 (pas encore codée). Le même garde-fou devra
  être ajouté sur `/auth/lien/{jeton}` quand la phase 26/27 le créera — pas un oubli, une
  dépendance d'ordre entre phases à ne pas perdre de vue.
- **Génération identifiant/mot de passe ajoutée dans `api/security.py`** (
  `generer_identifiant_synthetique`/`generer_mot_de_passe_aleatoire`, `secrets` stdlib)
  plutôt que "réutilisée" comme le supposait la doc initiale : ces fonctions n'existaient
  pas encore (même écart que ci-dessus, la phase 14 qui devait les poser n'a jamais été
  codée). La phase 26 (comptes provisionnés) devra réutiliser ces deux fonctions plutôt que
  d'en écrire une variante — pas de nouveau mécanisme à ce moment-là.
- `GET /admin/entreprises` renvoie `nombre_comptes` calculé à la volée (`COUNT` sur
  `utilisateurs.entreprise_id`), jamais stocké en double — cohérent avec le principe déjà
  appliqué aux valeurs dérivées ailleurs dans le projet (voir phase 29).
- Un compte `ADMIN` reste sans accès à aucune ressource métier tenant-scopée (garde-fou
  déjà posé par `api/tenant.py` en phase 24) — vérifié explicitement dans les tests de
  cette phase pour ne pas régresser à l'occasion de l'ajout de ses nouveaux pouvoirs admin.
- 238 tests au vert (219 précédents + 19 nouveaux/modifiés pour cette phase), `mypy`/`ruff`
  propres.
