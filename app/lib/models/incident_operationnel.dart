import 'statut_validation_terrain.dart';

/// Miroir Dart de `api.models.CategorieIncidentOperationnel`.
enum CategorieIncidentOperationnel {
  retard('retard', 'Retard'),
  dommage('dommage', 'Dommage'),
  accident('accident', 'Accident'),
  autre('autre', 'Autre');

  const CategorieIncidentOperationnel(this.valeur, this.libelle);
  final String valeur;
  final String libelle;

  static CategorieIncidentOperationnel depuisValeur(String valeur) =>
      CategorieIncidentOperationnel.values.firstWhere((c) => c.valeur == valeur);
}

/// Miroir Dart de `api.schemas.IncidentOperationnelEcriture`/`IncidentOperationnelLecture` — un
/// constat daté et catégorisé côté exécution, saisi par un compte `EMPLOYE` depuis le contexte
/// d'une tâche (voir docs/phase/phase-41-capture-terrain-validation-qr.md). Rattaché à
/// exactement une des cinq entités possibles côté serveur ; la saisie terrain mobile n'utilise
/// jamais que `tacheId` (même choix que `DeclarationPerte`, phase 40, et `ObservationClient`/
/// `ObservationLieu.tacheId` ci-dessus), les quatre autres champs de rattachement restant
/// disponibles pour une future saisie manager côté web.
class IncidentOperationnel {
  const IncidentOperationnel({
    this.id,
    required this.categorie,
    required this.constateLe,
    required this.texte,
    this.coutEstimeEur,
    this.missionId,
    this.trajetId,
    this.tacheId,
    this.camionId,
    this.blocId,
    this.statut = StatutValidationTerrain.declaree,
    this.supprimeLe,
    this.creeParId,
    this.creeLe,
    this.valideParId,
    this.valideLe,
    this.commentaireRejet,
  });

  factory IncidentOperationnel.depuisJson(Map<String, dynamic> json) =>
      IncidentOperationnel(
        id: json['id'] as String,
        categorie: CategorieIncidentOperationnel.depuisValeur(
          json['categorie'] as String,
        ),
        constateLe: DateTime.parse(json['constate_le'] as String),
        texte: json['texte'] as String,
        coutEstimeEur: (json['cout_estime_eur'] as num?)?.toDouble(),
        missionId: json['mission_id'] as String?,
        trajetId: json['trajet_id'] as String?,
        tacheId: json['tache_id'] as String?,
        camionId: json['camion_id'] as String?,
        blocId: json['bloc_id'] as String?,
        statut: StatutValidationTerrain.depuisValeur(json['statut'] as String),
        supprimeLe: json['supprime_le'] != null
            ? DateTime.parse(json['supprime_le'] as String)
            : null,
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
  final CategorieIncidentOperationnel categorie;
  final DateTime constateLe;
  final String texte;
  final double? coutEstimeEur;
  final String? missionId;
  final String? trajetId;
  final String? tacheId;
  final String? camionId;
  final String? blocId;
  final StatutValidationTerrain statut;
  final DateTime? supprimeLe;
  final String? creeParId;
  final DateTime? creeLe;
  final String? valideParId;
  final DateTime? valideLe;
  final String? commentaireRejet;

  Map<String, dynamic> versJsonEcriture() => {
    'categorie': categorie.valeur,
    'constate_le': constateLe.toIso8601String(),
    'texte': texte,
    if (coutEstimeEur != null) 'cout_estime_eur': coutEstimeEur,
    if (missionId != null) 'mission_id': missionId,
    if (trajetId != null) 'trajet_id': trajetId,
    if (tacheId != null) 'tache_id': tacheId,
    if (camionId != null) 'camion_id': camionId,
    if (blocId != null) 'bloc_id': blocId,
  };
}
