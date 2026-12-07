import 'statut_validation_terrain.dart';

/// Miroir Dart de `api.models.CategorieObservationLieu`.
enum CategorieObservationLieu {
  qualite('qualite', 'Qualité'),
  defaut('defaut', 'Défaut'),
  autre('autre', 'Autre');

  const CategorieObservationLieu(this.valeur, this.libelle);
  final String valeur;
  final String libelle;

  static CategorieObservationLieu depuisValeur(String valeur) =>
      CategorieObservationLieu.values.firstWhere((c) => c.valeur == valeur);
}

/// Miroir Dart de `api.schemas.ObservationLieuEcriture`/`ObservationLieuLecture` — un constat
/// physique ponctuel sur un lieu, saisi par un compte `EMPLOYE` depuis le contexte d'une tâche
/// de dépôt/récupération (voir docs/phase/phase-41-capture-terrain-validation-qr.md). `lieuId`
/// n'est jamais envoyé en écriture (porté par l'URL, voir
/// `CubiqqRepository.creerObservationLieu`) mais renvoyé en lecture.
class ObservationLieu {
  const ObservationLieu({
    this.id,
    this.lieuId,
    required this.categorie,
    required this.constateLe,
    required this.texte,
    this.missionId,
    this.tacheId,
    this.statut = StatutValidationTerrain.declaree,
    this.creeParId,
    this.creeLe,
    this.valideParId,
    this.valideLe,
    this.commentaireRejet,
  });

  factory ObservationLieu.depuisJson(Map<String, dynamic> json) =>
      ObservationLieu(
        id: json['id'] as String,
        lieuId: json['lieu_id'] as String?,
        categorie: CategorieObservationLieu.depuisValeur(
          json['categorie'] as String,
        ),
        constateLe: DateTime.parse(json['constate_le'] as String),
        texte: json['texte'] as String,
        missionId: json['mission_id'] as String?,
        tacheId: json['tache_id'] as String?,
        statut: StatutValidationTerrain.depuisValeur(json['statut'] as String),
        creeParId: json['cree_par_id'] as String?,
        creeLe: json['cree_le'] != null
            ? DateTime.parse(json['cree_le'] as String)
            : null,
        valideParId: json['valide_par_id'] as String?,
        valideLe: json['valide_le'] != null
            ? DateTime.parse(json['valide_le'] as String)
            : null,
        commentaireRejet: json['commentaire_rejet'] as String?,
      );

  final String? id;
  final String? lieuId;
  final CategorieObservationLieu categorie;
  final DateTime constateLe;
  final String texte;
  // Voir `ObservationClient.tacheId` — même principe de granularité.
  final String? tacheId;
  final String? missionId;
  final StatutValidationTerrain statut;
  final String? creeParId;
  final DateTime? creeLe;
  final String? valideParId;
  final DateTime? valideLe;
  final String? commentaireRejet;

  Map<String, dynamic> versJsonEcriture() => {
    'categorie': categorie.valeur,
    'constate_le':
        '${constateLe.year.toString().padLeft(4, '0')}-'
        '${constateLe.month.toString().padLeft(2, '0')}-'
        '${constateLe.day.toString().padLeft(2, '0')}',
    'texte': texte,
    if (missionId != null) 'mission_id': missionId,
    if (tacheId != null) 'tache_id': tacheId,
  };
}
