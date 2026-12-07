# Phase 14 — Comptes employé provisionnés par le responsable logistique

**Statut : remplacé par [phase 26](phase-26-comptes-equipe-multi-tenant.md)** — le passage
à un produit multi-tenant ([phase 24](phase-24-multi-tenant-fondations.md)) rend cette
phase obsolète telle quelle (elle suppose un seul responsable logistique global). Les
décisions ci-dessous restent la référence des choix produit déjà actés ; elles sont
reprises telles quelles par la phase 26, avec le seul ajout du scoping par entreprise.

## Objectif

Depuis la [phase 12](phase-12-securite-fiabilite.md), créer un compte (`Utilisateur`) n'est possible que via `scripts/creer_utilisateur.py`, exécuté par quelqu'un ayant un accès direct à la base — aucune inscription libre-service. Cohérent pour un compte `responsable_logistique` (accès complet en écriture), mais ça ne tient pas face à un usage réel avec des **intérimaires qui tournent** : un compte `employe` (lecture seule) par nouvelle personne, chaque jour ou chaque semaine, ne peut pas dépendre à chaque fois d'une intervention serveur.

Le but de cette phase : permettre à un responsable logistique de créer, lister et révoquer lui-même des comptes `employe` **depuis l'app**, avec identifiant et mot de passe générés aléatoirement, sans jamais pouvoir créer un compte à privilèges étendus — le principe de moindre privilège posé en phase 12 reste intact, seul le rôle `employe` devient auto-provisionnable.

Cette phase pose le modèle de données, la sécurité et le mécanisme de connexion. Le QR code et le bouton de partage natif (l'ergonomie de remise du lien à l'intérimaire) sont volontairement séparés en [phase 15](phase-15-partage-lien-connexion.md) : un lien texte qui fonctionne seul doit exister et être fiable avant d'investir dans sa mise en forme.

## Décisions actées avec l'utilisateur avant codage

1. **Rôle toujours `employe`, jamais `responsable_logistique`.** Un responsable ne peut provisionner que des comptes en lecture seule. Créer un autre compte responsable reste exclusivement réservé au script serveur existant — un responsable ne peut pas s'auto-élever ni élever un tiers en écrivant depuis l'app.
2. **Lien de connexion réutilisable, pas à usage unique.** Le même lien/jeton reconnecte à volonté tant qu'il n'est pas révoqué ou expiré (usage réel visé : un badge/QR affiché en continu sur le quai, pas un lien à régénérer à chaque connexion). Implication sécurité actée en conséquence : le jeton est une **valeur haute entropie stockée hachée** en base (jamais en clair), traité avec la même rigueur qu'un mot de passe (voir `Utilisateur.mot_de_passe_hache`) — sa réutilisabilité en fait un secret aussi sensible qu'un mot de passe, potentiellement plus exposé (affiché/imprimé).
3. **Double mécanisme de cycle de vie.** Révocation manuelle à tout moment par le responsable (ex. compte affiché par erreur, fin de mission de l'intérimaire) **et** expiration automatique par défaut (durée choisie à la création, ex. 1 jour / 7 jours) — les deux se cumulent, la première expiration ou révocation atteinte suffit à couper l'accès.
4. **Aucune adresse email réelle requise.** Identifiant et mot de passe sont générés aléatoirement et purement synthétiques (ex. `quai-4f8a2c@cubiqq.local`) — cohérent avec le fait que le serveur n'envoie jamais lui-même d'email (voir [phase 15](phase-15-partage-lien-connexion.md) : la remise du lien passe par le partage natif du téléphone, pas par une brique SMTP à construire).
5. **Libellé libre optionnel.** Un responsable qui gère plusieurs comptes provisionnés simultanément (plusieurs équipes/missions en parallèle) a besoin de les distinguer autrement que par un email aléatoire — un champ `libelle` texte libre, saisi à la création (ex. "Équipe quai — lundi"), purement descriptif, sans effet sur l'authentification.

## Périmètre technique

- `api/models.py::Utilisateur` : nouveaux champs nullables — `libelle` (texte), `provisionne_par_id` (FK `Utilisateur`, NULL = compte classique créé par script), `jeton_connexion_hache`, `expire_le`, `revoque_le`. Un compte est utilisable si `revoque_le IS NULL` et (`expire_le IS NULL` ou `expire_le > now()`).
- Migration Alembic dédiée.
- `api/security.py` : génération d'identifiant/mot de passe/jeton aléatoires (haute entropie, `secrets` stdlib), réutilisation de `hacher_mot_de_passe`/`verifier_mot_de_passe` pour le jeton (pas de nouveau mécanisme de hachage à maintenir).
- Nouveau routeur `api/routers/comptes_provisionnes.py` :
  - `POST /comptes-provisionnes` (réservé `responsable_logistique`) : crée le compte, renvoie **une seule fois** email/mot de passe/lien en clair (jamais restockés en clair, jamais rejouables depuis l'API ensuite).
  - `GET /comptes-provisionnes` (réservé `responsable_logistique`) : liste avec libellé, statut (actif/révoqué/expiré), date de création/expiration — jamais le mot de passe ni le jeton en clair.
  - `POST /comptes-provisionnes/{id}/revoquer` et `/reactiver` (réservé `responsable_logistique`).
- `api/routers/auth.py` : nouvel endpoint `POST /auth/lien/{jeton}`, public (c'est le mécanisme de connexion lui-même) — vérifie le jeton haché, le statut actif/non expiré, renvoie un `Jeton` JWT classique identique à `/auth/connexion`. Le login classique (`/auth/connexion`) doit lui aussi désormais rejeter un compte révoqué/expiré (garde-fou partagé entre les deux voies d'accès).
- Flutter : écran "Comptes de l'équipe" (liste + création + révocation/réactivation), accessible uniquement aux comptes `responsable_logistique` (même garde que les autres écrans d'administration). Écran de résultat de création affichant email/mot de passe/lien avec avertissement explicite ("à noter maintenant, non réaffichable").
- Gestion du lien côté app : deep link (universal link iOS / app link Android, ou schéma personnalisé `cubiqq://lien/<jeton>`) intercepté par l'app pour appeler `/auth/lien/{jeton}` et démarrer une session normale.

## Tâches

- [ ] Migration + champs `Utilisateur` (`libelle`, `provisionne_par_id`, `jeton_connexion_hache`, `expire_le`, `revoque_le`).
- [ ] Génération aléatoire email/mot de passe/jeton (`api/security.py`).
- [ ] `POST/GET /comptes-provisionnes`, `POST /comptes-provisionnes/{id}/revoquer`, `/reactiver`.
- [ ] `POST /auth/lien/{jeton}` ; garde-fou révoqué/expiré partagé avec `/auth/connexion`.
- [ ] Configuration du deep link (iOS/Android) et interception côté app Flutter.
- [ ] Écran "Comptes de l'équipe" (liste, création, révocation/réactivation), réservé aux responsables logistiques.
- [ ] Tests backend (génération, expiration, révocation/réactivation, garde-fous de rôle, non-rejouabilité du secret en clair) et Flutter.

## Critères de validation (Definition of Done)

- Un responsable logistique crée un compte `employe` depuis l'app sans jamais toucher au serveur ; le compte créé ne peut en aucun cas obtenir le rôle `responsable_logistique`, y compris en manipulant la requête (contrôle serveur, pas seulement l'UI).
- Le lien de connexion permet une connexion complète et répétée tant que le compte n'est ni révoqué ni expiré ; une tentative après révocation ou expiration échoue clairement (401), sur les deux voies (`/auth/connexion` et `/auth/lien/{jeton}`).
- Le mot de passe et le jeton ne sont jamais récupérables en clair après la création initiale (ni par un nouvel appel API, ni en base — uniquement hachés).
- La liste des comptes provisionnés est visible et gérable (révoquer/réactiver) uniquement par un `responsable_logistique`, jamais par un compte `employe`.
- Aucune régression sur les phases 1 à 13.
