# Phase 20 — Prix produits/boîtes et valorisation bloc/mission/trajet

**Statut : terminé**

## Objectif

Le prix n'existait nulle part dans le modèle (ni `Produit`, ni `Boite`, ni les fiches PDF de la
[phase 19](phase-19-fiches-pdf-logistiques.md)). Cette phase ajoute un prix de catalogue
consultable sur les produits et les boîtes, et une valorisation monétaire dérivée — consultable
sur un bloc, une mission ou un trajet — pour poser les bases d'une gestion comptable et d'une
optimisation des workflows (statistiques agrégées : voir
[phase 21](phase-21-statistiques-comptables.md)).

## Décisions actées avec l'utilisateur avant codage

1. **Devise unique EUR**, pas de configuration multi-devise — cohérent avec "pas de
   sur-architecture".
2. **`Boite.prix_unitaire_eur` est un prix de catalogue consultable** (coût de remplacement du
   contenant), mais n'est **jamais additionné** dans la valorisation d'un bloc — celle-ci ne
   reflète que la valeur des produits transportés (`Bloc.composition` ne référence que des
   produits, pas les boîtes réellement utilisées, voir [phase 17](phase-17-produits-et-boites.md)).
   Le coût d'emballage pourra être ajouté dans une phase ultérieure si le besoin se confirme à
   l'usage réel.
3. **`valeur_totale_eur` est calculé par le routeur à la lecture**, jamais persisté — même
   précédent que `TacheLecture.avertissements_stock`
   ([phase 18](phase-18-disponibilite-stock-produit.md)), mais appliqué à **tous** les endpoints
   de lecture (création/liste/lecture/modification/corbeille/restauration), pas seulement à
   l'écriture : le prix doit être consultable à tout moment, pas seulement au moment où une
   tâche est créée/modifiée.

## Périmètre technique

- `api/models.py` : `ProduitORM.prix_unitaire_eur`, `BoiteORM.prix_unitaire_eur`
  (`Numeric(10,2)`, `CheckConstraint(...>= 0)`, `server_default='0'`).
- Migration `b494aad5af58_prix_produits_boites.py` (ajout de colonne avec backfill, même piège
  que l'ajout d'`essieux`/`composition` documenté en phases 9/17).
- `api/schemas.py` : `ProduitEcriture.prix_unitaire_eur`, `BoiteEcriture.prix_unitaire_eur`
  (requis, `ge=0`) ; `BlocLecture`/`MissionLecture`/`TrajetLecture.valeur_totale_eur` (calculé,
  jamais en écriture).
- **Nouveau `api/valorisation.py`** (même rôle que `api/stock_produits.py`/`api/composition.py`) :
  `valeur_composition`, `valeur_bloc`, `valeur_taches` (déduplique les blocs référencés par
  plusieurs tâches), `valeur_mission`, `valeur_trajet`.
- `api/routers/blocs.py`, `api/routers/missions.py`, `api/routers/trajets.py` : chaque endpoint
  de lecture enveloppe sa réponse via `_lecture_avec_valeur` (calque exact de
  `api/routers/taches.py::_lecture_avec_avertissements`).
- `api/fiches_pdf.py` : `_LigneProduit` gagne `prix_unitaire_eur`/`valeur_totale_eur` ;
  `_section_fiche_client` affiche une colonne "Prix unit."/"Valeur" + une ligne de total ;
  `generer_fiche_trajet` affiche la valeur totale transportée dans l'en-tête.
- Flutter : `Produit`/`Boite` gagnent `prixUnitaireEur` (champ de formulaire, même patron que
  "Poids unitaire (kg)"/"Poids à vide (kg)") ; `Bloc`/`Mission`/`Trajet` gagnent
  `valeurTotaleEur` (lu depuis l'API, jamais envoyé en écriture) ; bandeau récapitulatif "Valeur
  transportée : X €" dans `trajet_detail_screen.dart` et `mission_detail_screen.dart`.

## Tâches

- [x] Migration + `ProduitORM.prix_unitaire_eur`/`BoiteORM.prix_unitaire_eur`.
- [x] Schémas Pydantic (`ProduitEcriture`/`BoiteEcriture.prix_unitaire_eur`,
      `BlocLecture`/`MissionLecture`/`TrajetLecture.valeur_totale_eur`).
- [x] `api/valorisation.py` + tests (`test_valorisation.py`, dédup incluse).
- [x] Routeurs blocs/missions/trajets (`_lecture_avec_valeur` sur tous les endpoints de lecture).
- [x] `api/fiches_pdf.py` (colonnes prix/valeur + total, valeur transportée en en-tête).
- [x] Tests backend (`test_produits.py`, `test_boites.py`, `test_fiches_pdf.py` étendus),
      `mypy --strict`/`ruff check`/suite complète.
- [x] Flutter : modèles `Produit`/`Boite`/`Bloc`/`Mission`/`Trajet`, champs de formulaire
      "Prix unitaire (€)", affichage catalogue, bandeaux de valorisation.
- [x] Tests Flutter (`produit_form_screen_test.dart`, `boite_form_screen_test.dart`,
      `produits_screen_test.dart`, `bloc_form_screen_test.dart`), `flutter analyze`/`flutter
      test`/`flutter build web`.

## Critères de validation (Definition of Done)

- Un produit et une boîte ont chacun un prix unitaire consultable et modifiable, jamais négatif.
- La valeur d'un bloc reflète sa composition (somme quantité × prix produit) ; celle d'une
  mission/d'un trajet agrège les blocs de ses tâches actives sans compter deux fois un bloc
  référencé par plusieurs tâches.
- Les fiches PDF trajet/client affichent prix unitaire, valeur par ligne, total par section, et
  valeur totale transportée en en-tête de la fiche trajet.
- Aucune régression sur les phases 1 à 19.

## Notes de complétion

### Backend

- **Vit dans `api/valorisation.py`, pas `engine/`** : même justification que
  `api/stock_produits.py`/`api/composition.py` — `Bloc.composition` est déjà décodé côté `api/`,
  la valorisation n'ajoute qu'une multiplication par un prix chargé depuis `ProduitORM`, aucune
  logique de domaine pure à isoler.
- **`_lecture_avec_valeur` appliqué à un périmètre plus large que son précédent
  `_lecture_avec_avertissements`** (phase 18, qui ne couvre que création/modification) : le choix
  ici est délibérément différent, car un prix doit être "consultable" à tout instant (y compris
  simple `GET`), alors qu'un avertissement de stock n'a de sens qu'au moment où une tâche change.
- **Vérifié réellement** : migration testée `upgrade`/`downgrade`/`upgrade` sur la base de
  développement réelle ; 364 tests backend verts (dont les nouveaux `test_valorisation.py` et les
  extensions de `test_fiches_pdf.py` vérifiant les montants réellement extraits du PDF via
  `pypdf`, pas seulement leur présence), `mypy --strict`/`ruff check` sans erreur.

### App Flutter

- Chaque test widget touchant un formulaire produit/boîte a dû gagner une entrée de texte pour
  le nouveau champ obligatoire "Prix unitaire (€)" (sinon la validation bloque silencieusement la
  soumission et l'assertion sur le corps envoyé échoue) — piège mineur mais systématique dès
  qu'un champ requis est ajouté à un formulaire déjà couvert par un test de bout en bout.
- **Vérifié réellement** : `flutter analyze` (0 issue), `flutter test` (seul échec :
  `journees_screen_test.dart`, préexistant et sensible à la date système, sans rapport avec cette
  phase — même constat que les phases 17/19), `flutter build web` (compilation réelle réussie).
