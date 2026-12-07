# Roadmap

Progression volontairement incrémentale — voir la règle directrice ci-dessous.

Le détail des tâches, critères de validation et statut de chaque phase est dans [docs/phase/](phase/) :
[Phase 1](phase/phase-1-modele-donnees.md) · [Phase 2](phase/phase-2-moteur-affectation.md) · [Phase 3](phase/phase-3-moteur-placement.md) · [Phase 4](phase/phase-4-visualisation.md) · [Phase 5](phase/phase-5-application-mobile.md) · [Phase 6](phase/phase-6-missions-trajets.md) · [Phase 7](phase/phase-7-cycle-vie-blocs.md) · [Phase 8](phase/phase-8-ar-camera.md) · [Phase 9](phase/phase-9-optimisations-avancees.md) · [Phase 10](phase/phase-10-demo-enrichie.md) · [Phase 11](phase/phase-11-rejeu-trajet.md) · [Phase 12](phase/phase-12-securite-fiabilite.md) · [Phase 13](phase/phase-13-planification-automatique.md) · [Phase 14](phase/phase-14-comptes-employe-a-la-volee.md) (remplacée) · [Phase 15](phase/phase-15-partage-lien-connexion.md) (remplacée) · [Phase 16](phase/phase-16-demo-android-locale.md) · [Phase 17](phase/phase-17-produits-et-boites.md) · [Phase 18](phase/phase-18-disponibilite-stock-produit.md) · [Phase 19](phase/phase-19-fiches-pdf-logistiques.md) · [Phase 20](phase/phase-20-prix-produits-boites-valorisation.md) · [Phase 21](phase/phase-21-statistiques-comptables.md) · [Phase 22](phase/phase-22-remplissage-camion-visualise.md) · [Phase 23](phase/phase-23-demo-android-enrichie.md) · [Phase 24](phase/phase-24-multi-tenant-fondations.md) · [Phase 25](phase/phase-25-api-admin-entreprises.md) · [Phase 26](phase/phase-26-comptes-equipe-multi-tenant.md) · [Phase 27](phase/phase-27-partage-lien-multi-tenant.md) · [Phase 28](phase/phase-28-clients-contraintes-trajet.md) · [Phase 29](phase/phase-29-historique-valeur-client.md) · [Phase 30](phase/phase-30-historisation-prix.md) · [Phase 31](phase/phase-31-aptitude-disponibilite-ressources.md) · [Phase 32](phase/phase-32-couts-exploitation-marge.md) · [Phase 33](phase/phase-33-pieces-jointes-generiques.md) · [Phase 34](phase/phase-34-journal-incidents-operationnels.md) · [Phase 35](phase/phase-35-app-web-fondations.md) · [Phase 36](phase/phase-36-app-web-parite-manager.md) · [Phase 37](phase/phase-37-recentrage-app-mobile-worker.md) · [Phase 38](phase/phase-38-durcissement-multi-tenant-doc.md) · [Phase 39](phase/phase-39-demo-virtuelle-commerciale.md) · [Phase 40](phase/phase-40-declaration-perte-produit.md)

Les bonnes pratiques et exigences de sécurité à suivre pour chaque phase sont dans [development-rules.md](development-rules.md).

```
PHASE 1 — Modèle de données
  + création camion
  + création bloc (chariot 4 roues / chariot 2 roues / palette)

PHASE 2 — Moteur d'affectation
  + poids
  + volume
  + dimensions

PHASE 3 — Moteur de placement 2D/3D

PHASE 4 — Visualisation
  + vue dessus
  + vue arrière
  + ordre de chargement

PHASE 5 — Application mobile

PHASE 6 — Missions, trajets et journées
  + flotte dédiée à une mission
  + trajets à plusieurs arrêts
  + journées

PHASE 7 — Cycle de vie des blocs
  + statut (à la maison / en mission / déposé)

PHASE 8 — AR / caméra
  + mesure
  + reconnaissance des chariots

PHASE 9 — Optimisations avancées
  + essieux
  + centre de gravité
  + contraintes de déchargement

PHASE 10 — Démo enrichie
  + jeu de données couvrant tous les types d'objets
  + missions dans les 3 statuts, cycle de vie des blocs illustré

PHASE 11 — Rejeu du trajet, explication, anti-manutention
  + swipe arrêt par arrêt (2D et 3D)
  + explication textuelle du placement
  + préférence anti-manutention (jamais bloquante)

PHASE 12 — Sécurité, fiabilité, revue des accès concurrents
  + garde-fou sur le secret JWT par défaut
  + suppression de l'inscription libre-service
  + correction de la cascade de restauration de la corbeille

PHASE 13 — Planification automatique d'une mission
  + sélection blocs/camions disponibles/arrêts à la création
  + minimisation du nombre de camions utilisés
  + génération automatique du trajet/des arrêts/des tâches

PHASE 14 — Comptes employé provisionnés par le responsable logistique [REMPLACÉE PAR PHASE 26]
  + création/liste/révocation de comptes employé (lecture seule) depuis l'app
  + identifiant, mot de passe et lien de connexion générés aléatoirement
  + expiration automatique + révocation manuelle

PHASE 15 — Partage du lien de connexion : QR code et bouton de partage natif [REMPLACÉE PAR PHASE 27]
  + QR code encodant le lien de connexion
  + bouton de partage natif (email/SMS/WhatsApp... au choix du responsable)
  + connexion par scan QR

PHASE 16 — Démo Android locale (hors-ligne)
  + données de démo (flotte, blocs, missions, calculs, vues 2D) embarquées dans l'apk
  + aucun réseau requis une fois l'app installée (plus de dépendance à adb reverse/au Mac)
  + moteur de démonstration local pour un calcul sur des données créées en direct

PHASE 17 — Produits, boîtes et composition des blocs
  + catalogue de produits (taille/poids unitaires) et de boîtes (conditionnement, stock, capacité par produit)
  + composition d'un bloc à partir de produits/quantités
  + estimation heuristique de la taille/du poids du bloc, toujours éditable

PHASE 18 — Disponibilité datée du stock produit
  + stock produit ajusté automatiquement à la clôture d'une mission
  + simulation d'un solde chronologique (dépôts/récupérations datés) au rattachement d'un bloc à une tâche de dépôt
  + avertissement non bloquant en cas de rupture projetée

PHASE 19 — Fiches PDF logistiques et logo d'entreprise
  + fiche trajet imprimable pour l'employé/intérimaire/prestataire
  + fiche client imprimable (quantités livrées/enlevées, signature, commentaire de manquement)
  + logo de l'entreprise stocké en base, affiché en en-tête des fiches générées

PHASE 20 — Prix produits/boîtes et valorisation bloc/mission/trajet
  + prix de catalogue sur produits et boîtes
  + valorisation monétaire dérivée (bloc / mission / trajet)

PHASE 21 — Statistiques comptables (v1)
  + agrégats sur intervalle de dates : valeur/poids transportés par journée
  + taux de remplissage moyen par camion

PHASE 22 — Remplissage camion visualisé arrêt par arrêt
  + jauge de remplissage (poids/volume) à côté du sélecteur d'étape du rejeu

PHASE 23 — Démo Android enrichie (calendrier dense, prix, PDF, logo)
  + mise à niveau de la démo locale (phase 16) après les phases 17-19
  + jeu de données démo enrichi (produits/boîtes, prix, fiches PDF, logo)

PHASE 24 — Fondations multi-tenant
  + entreprises multipliables (au lieu du singleton actuel)
  + nouveau rôle ADMIN, entreprise_id scopé sur tout le modèle métier
  + isolation stricte vérifiée par test sur chaque endpoint

PHASE 25 — API admin (gestion des entreprises clientes)
  + création/liste/activation/désactivation d'une entreprise cliente
  + création automatique du premier compte manager de l'entreprise

PHASE 26 — Comptes équipe provisionnés (multi-tenant) [REMPLACE PHASE 14]
  + reprise intégrale des décisions de la phase 14, scopée par entreprise

PHASE 27 — Partage du lien de connexion (multi-tenant) [REMPLACE PHASE 15]
  + reprise intégrale des décisions de la phase 15

PHASE 28 — Clients, lieux et contraintes de trajet réutilisables
  + Client (relationnel : contact, comportement) distinct de Lieu (physique : adresse, accès)
  + journal d'observations daté/catégorisé (pas de champ "notes" texte libre)
  + rattachement bloc/arrêt → Lieu, réutilisé automatiquement à chaque trajet

PHASE 29 — Historique et valeur du client
  + valeur/fréquence de livraison dérivées (aucune donnée redondante, calcul sur l'existant)
  + rattachement employé ↔ tâche pour savoir précisément qui a rencontré quel client
  + état de la relation : indicateurs calculés + statut ajustable par le manager

PHASE 30 — Historisation des prix (valorisation figée dans le temps)
  + corrige une lecture de prix en direct dans api/valorisation.py (phase 20, vérifié dans le code)
  + prix figé sur chaque ligne de composition au moment de l'écriture
  + un historique passé ne bouge plus si le catalogue change

PHASE 31 — Aptitude et disponibilité des ressources (camions, employés)
  + statut opérationnel du camion (en service / en maintenance / hors service)
  + téléphone, compétences/habilitations datées et indisponibilités sur l'employé
  + avertissement non bloquant si une ressource à risque est affectée

PHASE 32 — Coûts d'exploitation et marge
  + ProduitORM.prix_unitaire_eur scindé en prix_achat/prix_vente (marge commerciale)
  + coûts camion (km/fixe), distance trajet, frais divers, taux horaire employé (sensible, manager/admin only)
  + coûts figés sur la Tache à l'exécution (même logique que le prix figé, phase 30) ; marge dérivée, jamais stockée

PHASE 33 — Pièces jointes génériques (photos, documents)
  + table de pièces jointes réutilisable (observations, incidents, tâches)
  + support de la preuve de livraison / du dommage constaté

PHASE 34 — Journal d'incidents opérationnels
  + symétrique du journal d'observations (phase 28) côté exécution (mission/trajet/tâche/camion/bloc)
  + catégorisé, daté et chiffrable (cout_estime_eur, alimente la marge phase 32), jamais bloquant

PHASE 35 — App web "data" (manager) — fondations
  + nouveau client React/TypeScript, authentification + layout multi-onglets
  + grille de données fonctionnelle sur un onglet de référence

PHASE 36 — App web "data" — parité fonctionnelle manager
  + tous les onglets manager (camions/blocs/produits/boîtes/clients/missions/comptes/stats)
  + le web devient le point d'entrée principal du responsable logistique

PHASE 37 — Recentrage de l'app mobile sur le rôle worker
  + suppression des écrans de création/édition manager de Flutter
  + app mobile réduite à la consultation terrain (plan, rejeu, calendrier)

PHASE 38 — Durcissement sécurité multi-tenant et mise à jour documentation produit
  + audit transverse anti-fuite cross-tenant (IDOR) sur tous les endpoints
  + mise à jour architecture.md/product.md/roadmap.md/positioning.md

PHASE 39 — Démo virtuelle commerciale (page de pilotage, stack réelle)
  + page autonome qui pilote l'API/web manager/mobile réellement démarrés (iframes, appels API réels)
  + double usage démo commerciale + interface de test manuel, réutilise/complète l'outillage `make demo`
  + parcours en 9 écrans : saisie terrain mobile (observation/perte/incident) puis validation manager par scan QR (phases 40/41)

PHASE 40 — Déclaration de perte produit (terrain → validation manager)
  + un employé déclare une perte structurée (produit + quantité) sur une tâche de dépôt/récupération
  + effet sur le stock et la marge différé à la validation par le responsable logistique

PHASE 41 — Capture terrain et validation manager par pointeur QR
  + généralise le workflow déclaré/validé/rejeté de la phase 40 aux observations client/lieu et aux incidents opérationnels
  + un compte employé peut désormais saisir depuis le mobile ; le QR affiché au retour n'encode qu'un identifiant de trajet, jamais les données elles-mêmes
```

## Règle directrice

> Ne pas sur-architecturer. Ne pas implémenter l'AR, l'IA ou l'optimisation complexe au début. Construire progressivement un noyau de calcul fiable, testable et indépendant de l'interface.

Le véritable cœur de valeur du projet **n'est pas la caméra** (voir [vision.md](vision.md)) — c'est le moteur capable de prendre une flotte de camions + un ensemble de charges et de produire un plan de chargement valide (voir [optimization.md](optimization.md)). Les phases 1 à 4 constituent ce noyau et doivent être solides avant d'attaquer les phases 5 à 9.
