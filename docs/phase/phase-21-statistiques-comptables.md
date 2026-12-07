# Phase 21 — Statistiques comptables (v1)

**Statut : terminé**

## Objectif

Une fois le prix des produits/boîtes et la valorisation bloc/mission/trajet en place
([phase 20](phase-20-prix-produits-boites-valorisation.md)), permettre à l'entreprise de
consulter des agrégats simples sur un intervalle de dates : valeur/poids transportés par
journée, et taux de remplissage moyen par camion — pour la comptabilité et l'optimisation des
workflows.

## Décisions actées avec l'utilisateur avant codage

1. **Un seul endpoint d'agrégation en v1**, pas de nouvelle table ni de BI complet — cohérent
   avec "pas de sur-architecture". D'autres agrégats pourront être ajoutés une fois ceux-ci
   validés à l'usage réel (même philosophie que
   [phase 9](phase-9-optimisations-avancees.md)/la mémoire projet sur Hughes : ne pas ajuster
   sans retour d'usage réel).
2. **Le taux de remplissage réutilise les étapes de rejeu déjà stockées** dans les calculs
   rattachés à une mission ([phase 11](phase-11-rejeu-trajet.md)) plutôt que d'introduire un
   nouveau calcul serveur dédié — même source de données que la jauge Flutter
   ([phase 22](phase-22-remplissage-camion-visualise.md)), formule identique mais réimplémentée
   dans chaque langage faute de champ API partagé (voir phase 22).
3. **Flutter : liste/tableau, pas de graphique** — un tableau de bord visuel plus riche est un
   fast-follow naturel, pas un prérequis de cette phase.
4. **Réservé au responsable logistique**, comme les autres vues d'ensemble sensibles (lancement
   de calcul, gestion du logo) — accessible depuis l'écran Paramètres plutôt qu'un nouvel onglet
   de navigation fixe (cohérent avec le principe déjà acté en phase 19 pour le logo : pas de
   nouvel onglet pour un écran réservé à un rôle).

## Périmètre technique

- **Nouveau `api/statistiques.py`** (même rôle que `api/stock_produits.py`) :
  `statistiques_par_journee` (agrège `valeur_taches`/poids des blocs dédupliqués par mission
  active d'une journée), `statistiques_par_camion` (relit `CalculORM.resultat.plans[camion_id]
  .etapes[].blocs_a_bord` des calculs rattachés à une mission de l'intervalle, croisé avec
  poids/volume des blocs et capacité du camion via `camion_orm_vers_domaine`/
  `bloc_orm_vers_domaine` pour bénéficier du repli sur les dimensions brutes quand
  `volume_utile_m3`/`volume_m3` est `NULL`).
- `api/schemas.py` : `StatistiqueJournee`, `StatistiqueCamion`, `StatistiquesComptables`.
- `api/routers/statistiques.py` : `GET /statistiques/comptabilite?debut=date&fin=date`, réservé
  responsable logistique.
- Flutter : `StatistiquesComptables`/`StatistiqueJournee`/`StatistiqueCamion` (modèles),
  `CubiqqRepository.obtenirStatistiquesComptables`, `statistiques_screen.dart` (sélecteur de
  dates + deux listes), accès depuis `parametres_screen.dart` (nouvelle section "Statistiques",
  gardée par `peutEditer`).

## Tâches

- [x] `api/statistiques.py` + tests (`test_statistiques.py` : agrégation, dédup, filtrage par
      intervalle, contrôle d'accès).
- [x] Schémas + routeur + enregistrement dans `api/main.py`.
- [x] `mypy --strict`/`ruff check`/suite complète backend.
- [x] Modèles Flutter + méthode repository + `statistiques_screen.dart` + section Paramètres.
- [x] Test Flutter (`statistiques_screen_test.dart`), `flutter analyze`/`flutter test`.

## Critères de validation (Definition of Done)

- Un responsable logistique peut consulter, sur un intervalle de dates choisi, la valeur et le
  poids transportés par journée, ainsi que le taux de remplissage moyen (poids et volume) de
  chaque camion ayant fait l'objet d'un calcul rattaché à une mission sur cet intervalle.
- Un employé se voit refuser l'accès (403).
- Un bloc référencé par plusieurs tâches d'une même mission n'est jamais compté deux fois dans
  le poids agrégé.
- Aucune régression sur les phases 1 à 20.

## Notes de complétion

### Backend

- **Aucune nouvelle donnée persistée** : tout est dérivé à la volée de `Journee`/`Mission`/
  `Tache`/`CalculORM` déjà existants — cohérent avec le principe "agrégat informatif, jamais une
  nouvelle source de vérité" déjà appliqué à `api/stock_produits.py`.
- **Réutilisation de `camion_orm_vers_domaine`/`bloc_orm_vers_domaine`** plutôt qu'un recalcul
  manuel du volume par défaut : ces adaptateurs (déjà utilisés par `api/routers/calculs.py`)
  appliquent le repli du domaine (`engine.models.Camion`/`Bloc.__post_init__`) quand
  `volume_utile_m3`/`volume_m3` est `NULL` en base — évite de dupliquer cette formule une
  troisième fois.
- **Vérifié réellement** : tests construisant un vrai calcul via `POST /calculs` (pas de résultat
  simulé à la main) puis vérifiant les montants exacts renvoyés par
  `GET /statistiques/comptabilite` ; suite complète backend verte, `mypy --strict`/`ruff check`
  sans erreur.

### App Flutter

- **Pas de `ChangeNotifierProvider` dédié** : `StatistiquesScreen` appelle directement
  `CubiqqRepository` dans son état local (`AsyncValue`) — écran ponctuel à intervalle choisi par
  l'utilisateur, pas une liste partagée entre plusieurs écrans, donc pas de justification à un
  provider global (cohérent avec "pas de sur-architecture").
- **Vérifié réellement** : `flutter analyze` (0 issue), `flutter test` (nouveau
  `statistiques_screen_test.dart` vert, aucune régression sur les tests existants).
