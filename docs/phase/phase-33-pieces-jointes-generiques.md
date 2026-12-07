# Phase 33 — Pièces jointes génériques (photos, documents)

**Statut : terminée**

## Objectif

Aujourd'hui, la seule pièce binaire gérée par le projet est le logo d'entreprise
(`EntrepriseORM.logo`, voir [phase 19](phase-19-fiches-pdf-logistiques.md)/
[phase 24](phase-24-multi-tenant-fondations.md)) — aucune capacité générique de joindre un
fichier (photo, document) à quoi que ce soit d'autre. Un usage de terrain (logistique ou
non) en a pourtant besoin en permanence : preuve de livraison, dommage constaté, document
signé. Cette phase pose une capacité de pièce jointe **réutilisable par n'importe quelle
entité**, pensée pour être le support des observations/incidents (phases 28, 33) et de la
preuve de livraison.

## Décisions actées avec l'utilisateur avant codage

1. **Une table de pièces jointes générique**, pas un champ binaire dupliqué sur chaque
   entité qui pourrait en avoir besoin (Observation, Tache, Incident...) — rattachement
   par `(type_entite, entite_id)`, cohérent avec le fait que 3+ cas d'usage réels sont déjà
   identifiés (Observation client/lieu de la phase 28, Incident de la phase 34, preuve de
   livraison sur une Tache) : development-rules.md n'interdit pas de généraliser, seulement
   de le faire *avant* d'avoir 2-3 cas réels démontrés — ici, ils le sont.
2. **Stockage hors base de données** (ex. object storage S3-compatible), la table ne porte
   que les métadonnées + une référence — cohérent avec le choix déjà fait pour le logo
   d'entreprise d'éviter de faire grossir Postgres avec des blobs, à réévaluer si ce choix
   diverge de celui déjà en place pour `EntrepriseORM.logo` (`LargeBinary` en base) : à
   trancher explicitement au moment de coder cette phase plutôt que de dupliquer un choix
   fait pour un cas isolé (un seul logo par entreprise) sans le rediscuter pour un usage à
   fort volume (potentiellement des dizaines de photos par mission).
3. **Types acceptés restreints** (images courantes, PDF) avec une taille maximale — jamais
   d'upload de type arbitraire, cohérent avec development-rules.md (validation stricte des
   entrées côté serveur).

## Périmètre technique

- Nouvelle table `PieceJointe` (`entreprise_id`, `type_entite` enum `OBSERVATION_CLIENT` /
  `OBSERVATION_LIEU` / `INCIDENT` / `TACHE`, `entite_id` UUID, `nom_fichier`,
  `type_mime`, `taille_octets`, `reference_stockage`, `cree_par_id`, `cree_le`) — pas de
  contrainte FK stricte sur `entite_id` (polymorphique par construction), validation
  applicative de la cohérence `type_entite`/`entite_id` à l'écriture.
- `api/routers/pieces_jointes.py` : `POST /pieces-jointes` (upload, multipart), `GET
  /pieces-jointes?type_entite=...&entite_id=...`, `DELETE /pieces-jointes/{id}` — scopés
  entreprise.
- Choix de stockage tranché et documenté à l'implémentation (voir décision 2).

## Tâches

- [x] Trancher le stockage (base vs object storage) et le documenter.
- [x] `PieceJointe` (migration).
- [x] `api/routers/pieces_jointes.py` (upload, liste, suppression).
- [x] Validation type MIME/taille.
- [x] Tests (upload valide/invalide, isolation entreprise, cohérence type_entite/entite_id).

## Critères de validation (Definition of Done)

- Une pièce jointe peut être attachée à une Observation, un Incident (une fois
  [phase 34](phase-34-journal-incidents-operationnels.md) livrée) ou une Tâche, et
  listée/supprimée depuis son entité d'origine.
- Un type de fichier non autorisé ou une taille excessive est rejeté clairement (422), pas
  silencieusement tronqué ou planté.
- Isolation entreprise vérifiée.
- Aucune régression sur les phases 1 à 32.

## Notes de complétion (2026-09-19)

- **Stockage tranché avec l'utilisateur avant codage** (voir décision 2 ci-dessus) :
  `LargeBinary` en base, même choix que `EntrepriseORM.logo` — pas d'object storage externe à
  ce stade. Le champ `PieceJointeORM.contenu` remplace le `reference_stockage` envisagé dans le
  périmètre technique initial (qui anticipait l'alternative object storage).
- **`INCIDENT` volontairement absent de `TypeEntitePieceJointe`** à ce stade : la table
  `IncidentOperationnel` de la [phase 34](phase-34-journal-incidents-operationnels.md) n'existe
  pas encore (vérifié dans le code avant d'écrire l'enum) — l'ajouter maintenant aurait été une
  valeur d'enum sans entité à valider, contraire à development-rules.md ("pas de
  sur-architecture"). `INCIDENT` s'ajoutera par une nouvelle révision Alembic à la phase 34,
  même principe déjà utilisé pour `RoleUtilisateur.ADMIN` en
  [phase 24](phase-24-multi-tenant-fondations.md) (deux migrations, Postgres interdisant
  d'utiliser une valeur d'ENUM tout juste ajoutée dans la même transaction).
- Types acceptés : PNG, JPEG, PDF — signature d'octets vérifiée en plus du `content_type`
  déclaré (même garde-fou que `api/routers/entreprise.py::definir_logo`), jamais une confiance
  aveugle au client. Taille maximale : 10 Mo (contre 2 Mo pour le logo — une photo de terrain
  est réalistiquement plus volumineuse qu'un logo d'entreprise).
- **Cohérence `type_entite`/`entite_id` validée par dispatch explicite** (une fonction de
  vérification d'existence par type dans `api/routers/pieces_jointes.py`, pas un dictionnaire
  de classes ORM generique) — évite de typer une classe ORM polymorphique en `type` (mypy
  strict ne peut pas garantir un attribut commun `id`/`entreprise_id` sur un `type` nu sans
  `Any`, qui aurait été un `Any` non justifié au sens de development-rules.md).
- **`GET /pieces-jointes` renvoie uniquement les métadonnées** (`PieceJointeLecture`, jamais le
  contenu binaire) ; le contenu se lit via `GET /pieces-jointes/{id}/contenu` (même schéma que
  le logo), pour ne pas alourdir une liste avec des blobs.
- **Écriture réservée à `RESPONSABLE_LOGISTIQUE`** (`POST`/`DELETE`), lecture ouverte à tout
  rôle scopé à l'entreprise — même convention que tous les autres routeurs du projet
  (`EMPLOYE` reste en lecture seule sur l'intégralité du backend à ce jour, aucune phase ne l'a
  changé). Signalé explicitement ici car conceptuellement discutable pour un cas d'usage comme
  "preuve de livraison" capturée sur le terrain par un intérimaire — à rouvrir si un besoin réel
  d'upload côté `EMPLOYE` se présente, pas anticipé maintenant.
- **`pyproject.toml`** : `fastapi.Form` ajouté à `tool.ruff.lint.flake8-bugbear.extend-immutable-calls`
  (déjà `fastapi.Depends`/`fastapi.File`) — premier endpoint du projet à combiner `Form` et
  `File` dans un même upload multipart (métadonnées `type_entite`/`entite_id` à côté du
  fichier), ruff signalait `Form(...)` comme un faux positif B008 sans cet ajout.
- Migration `1b91074914d7` (table seule, pas de colonne ajoutée sur une table existante — pas
  de split de transaction nécessaire, contrairement à la phase 24).
- Pas d'impact Flutter : aucun schéma de sortie existant modifié, seulement de nouveaux
  endpoints additifs. Pas d'écran mobile pour cette phase (cohérent avec le recentrage worker
  de la [phase 37](phase-37-recentrage-app-mobile-worker.md) — c'est un outil manager).
- 346 tests backend au vert (333+13), mypy strict et ruff propres sur le code de cette phase
  (dette de lint préexistante non liée à cette phase laissée telle quelle, hors périmètre).
