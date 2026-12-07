import 'statut_validation_terrain.dart';

/// Miroir Dart de `api.models.CategorieObservationClient`.
enum CategorieObservationClient {
  qualite('qualite', 'Qualité'),
  defaut('defaut', 'Défaut'),
  comportement('comportement', 'Comportement'),
  autre('autre', 'Autre');

  const CategorieObservationClient(this.valeur, this.libelle);
  final String valeur;
  final String libelle;

  static CategorieObservationClient depuisValeur(String valeur) =>
      CategorieObservationClient.values.firstWhere((c) => c.valeur == valeur);
}

/// Miroir Dart de `api.schemas.ObservationClientEcriture`/`ObservationClientLecture` — un
/// constat daté et catégorisé sur un client, saisi par un compte `EMPLOYE` depuis le contexte
/// d'une tâche de dépôt/récupération (voir
/// docs/phase/phase-41-capture-terrain-validation-qr.md). `clientId` n'est jamais envoyé en
/// écriture (porté par l'URL, voir `CubiqqRepository.creerObservationClient`) mais renvoyé en
/// lecture.
class ObservationClient {
  const ObservationClient({
    this.id,
    this.clientId,
    required this.categorie,
    this.score,
    required this.constateLe,
    required this.texte,
    this.missionId,
    this.tacheId,
    this.employeId,
    this.statut = StatutValidationTerrain.declaree,
    this.creeParId,
    this.creeLe,
    this.valideParId,
    this.valideLe,
    this.commentaireRejet,
  });

  factory ObservationClient.depuisJson(Map<String, dynamic> json) =>
      ObservationClient(
        id: json['id'] as String,
        clientId: json['client_id'] as String?,
        categorie: CategorieObservationClient.depuisValeur(
          json['categorie'] as String,
        ),
        score: json['score'] as int?,
        constateLe: DateTime.parse(json['constate_le'] as String),
        texte: json['texte'] as String,
        missionId: json['mission_id'] as String?,
        tacheId: json['tache_id'] as String?,
        employeId: json['employe_id'] as String?,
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
  final String? clientId;
  final CategorieObservationClient categorie;
  final int? score;
  final DateTime constateLe;
  final String texte;
  // Rattachement fin à une tâche (voir décision de granularité de la phase 41) — permet au
  // QR-pointeur d'un trajet de retrouver précisément les observations en attente ; toujours
  // renseigné pour une saisie terrain mobile (contrairement à `missionId`, réservé aux saisies
  // manager directes depuis le web).
  final String? tacheId;
  final String? missionId;
  final String? employeId;
  final StatutValidationTerrain statut;
  final String? creeParId;
  final DateTime? creeLe;
  final String? valideParId;
  final DateTime? valideLe;
  final String? commentaireRejet;

  Map<String, dynamic> versJsonEcriture() => {
    'categorie': categorie.valeur,
    if (score != null) 'score': score,
    'constate_le':
        '${constateLe.year.toString().padLeft(4, '0')}-'
        '${constateLe.month.toString().padLeft(2, '0')}-'
        '${constateLe.day.toString().padLeft(2, '0')}',
    'texte': texte,
    if (missionId != null) 'mission_id': missionId,
    if (tacheId != null) 'tache_id': tacheId,
    if (employeId != null) 'employe_id': employeId,
  };
}
