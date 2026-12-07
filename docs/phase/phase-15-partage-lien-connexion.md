# Phase 15 — Partage du lien de connexion : QR code et bouton de partage natif

**Statut : remplacé par [phase 27](phase-27-partage-lien-multi-tenant.md)** — même
raison que la [phase 14](phase-14-comptes-employe-a-la-volee.md) : dépend de comptes
provisionnés désormais multi-tenant. Aucune décision produit ne change, la phase 27
reprend celles-ci à l'identique.

## Objectif

La [phase 14](phase-14-comptes-employe-a-la-volee.md) pose un compte `employe` provisionnable et un lien de connexion fonctionnel, mais le responsable logistique doit encore le transmettre "à la main" (copier-coller). Cette phase ajoute les deux moyens de remise demandés — un QR code affichable/imprimable, et un bouton de partage utilisant le partage natif du téléphone — pour que la remise du lien à un intérimaire soit aussi rapide que sa création.

## Décisions actées avec l'utilisateur avant codage

1. **Aucune brique d'envoi d'email côté serveur.** "Envoyer par mail" veut dire : le responsable appuie sur un bouton "Partager" qui ouvre le partage natif du téléphone (celui déjà utilisé par toutes les apps pour partager un lien/texte), et choisit lui-même le canal (email, SMS, WhatsApp...). Le serveur ne construit ni n'envoie jamais d'email — pas de SMTP à opérer, à sécuriser ni à faire évoluer.
2. **Le QR code encode exactement le même lien** que celui déjà généré en [phase 14](phase-14-comptes-employe-a-la-volee.md) — pas un mécanisme de connexion parallèle. Comme le lien est réutilisable (décision actée en phase 14), le QR reste valable et peut être réaffiché/rescanné tant que le compte n'est pas révoqué ou expiré.

## Périmètre technique

- Flutter : génération d'une image QR à partir du lien (bibliothèque QR côté client, ex. `qr_flutter`) sur l'écran de résultat de création d'un compte provisionné et sur le détail d'un compte existant dans la liste (phase 14) — pas de nouvel appel serveur, le lien est déjà connu du client.
- Flutter : bouton "Partager" (ex. plugin `share_plus`) sur ces mêmes écrans, déclenchant le partage natif du texte/lien.
- Flutter : sur l'écran de connexion, une option "Se connecter via QR" qui ouvre la caméra (ex. plugin `mobile_scanner`), extrait le jeton du lien scanné et appelle `POST /auth/lien/{jeton}` (endpoint déjà posé en phase 14) — aucune nouvelle route serveur nécessaire pour cette phase.
- Permissions caméra (iOS/Android) pour le scan, dans la continuité de la configuration déjà présente pour d'autres usages caméra du projet (voir [phase 8](phase-8-ar-camera.md)).

## Tâches

- [ ] Génération et affichage du QR code (écran de création + détail d'un compte provisionné).
- [ ] Bouton de partage natif (mêmes écrans).
- [ ] Écran de connexion : option de scan QR, extraction du jeton, appel à `/auth/lien/{jeton}`.
- [ ] Gestion des permissions caméra et des refus de permission (message clair, pas de crash).
- [ ] Tests Flutter (génération du QR à partir d'un lien connu, extraction du jeton depuis un contenu scanné valide/invalide).

## Critères de validation (Definition of Done)

- Depuis l'écran de création d'un compte provisionné, le responsable peut soit partager le lien via le partage natif du téléphone, soit présenter le QR code affiché à l'écran — sans quitter l'app ni ressaisir aucune information.
- Scanner le QR avec l'app connecte directement le compte correspondant, avec le même comportement (succès/échec, révoqué/expiré) que saisir le lien manuellement en [phase 14](phase-14-comptes-employe-a-la-volee.md).
- Un QR invalide, corrompu ou ne correspondant à aucun jeton connu produit un message d'erreur clair, jamais un crash ni un état indéterminé.
- Aucune régression sur les phases 1 à 14.
