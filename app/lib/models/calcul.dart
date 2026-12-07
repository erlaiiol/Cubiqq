enum StatutCalcul {
  succes('succes'),
  echec('echec');

  const StatutCalcul(this.valeur);
  final String valeur;

  static StatutCalcul depuisValeur(String valeur) =>
      StatutCalcul.values.firstWhere((s) => s.valeur == valeur);
}

/// Position et orientation d'un bloc dans un camion — miroir de
/// `engine.placement.PositionBloc`. `xCm = 0` est le fond du camion, `xCm` croissant se
/// rapproche de la porte (voir docs/phase/phase-3-moteur-placement.md).
class PositionBloc {
  const PositionBloc({
    required this.xCm,
    required this.yCm,
    required this.zCm,
    required this.longueurCm,
    required this.largeurCm,
    required this.hauteurCm,
  });

  factory PositionBloc.depuisJson(Map<String, dynamic> json) => PositionBloc(
    xCm: (json['x_cm'] as num).toDouble(),
    yCm: (json['y_cm'] as num).toDouble(),
    zCm: (json['z_cm'] as num).toDouble(),
    longueurCm: (json['longueur_cm'] as num).toDouble(),
    largeurCm: (json['largeur_cm'] as num).toDouble(),
    hauteurCm: (json['hauteur_cm'] as num).toDouble(),
  );

  final double xCm;
  final double yCm;
  final double zCm;
  final double longueurCm;
  final double largeurCm;
  final double hauteurCm;
}

/// Un point de la mission où la composition du chargement change — miroir de
/// `api.mission_taches.EtapeChargement` (voir docs/phase/phase-11-rejeu-trajet.md). Sert au
/// rejeu "swipe" du chargement arrêt par arrêt ; vide pour un calcul ad hoc (sans mission).
class EtapeChargement {
  const EtapeChargement({
    required this.libelle,
    this.arretId,
    required this.blocsABord,
  });

  factory EtapeChargement.depuisJson(Map<String, dynamic> json) => EtapeChargement(
    libelle: json['libelle'] as String,
    arretId: json['arret_id'] as String?,
    blocsABord: List<String>.from(json['blocs_a_bord'] as List),
  );

  final String libelle;
  final String? arretId;
  final List<String> blocsABord;
}

/// Plan de placement pour un camion — miroir de `engine.placement.PlanPlacement`, enrichi de
/// la coloration par adjacence (`engine.rendering.assigner_couleurs`), des alertes déjà
/// formatées côté API, et — depuis la phase 11 — du rejeu par étape et de l'explication du
/// placement de chaque bloc.
class PlanCamion {
  const PlanCamion({
    required this.faisable,
    required this.positions,
    required this.ordreChargement,
    required this.sequenceChargement,
    required this.couleurs,
    required this.alertes,
    this.avertissements = const [],
    this.etapes = const [],
    this.explications = const {},
  });

  factory PlanCamion.depuisJson(Map<String, dynamic> json) => PlanCamion(
    faisable: json['faisable'] as bool,
    positions: (json['positions'] as Map<String, dynamic>).map(
      (id, valeur) =>
          MapEntry(id, PositionBloc.depuisJson(valeur as Map<String, dynamic>)),
    ),
    ordreChargement: List<String>.from(json['ordre_chargement'] as List),
    sequenceChargement: List<String>.from(json['sequence_chargement'] as List),
    couleurs: Map<String, String>.from(json['couleurs'] as Map),
    alertes: List<String>.from(json['alertes'] as List),
    avertissements: List<String>.from(
      (json['avertissements'] as List?) ?? const [],
    ),
    etapes: ((json['etapes'] as List?) ?? const [])
        .map((e) => EtapeChargement.depuisJson(e as Map<String, dynamic>))
        .toList(),
    explications: Map<String, String>.from(
      (json['explications'] as Map?) ?? const {},
    ),
  );

  final bool faisable;
  final Map<String, PositionBloc> positions;
  final List<String> ordreChargement;
  final List<String> sequenceChargement;
  final Map<String, String> couleurs;
  final List<String> alertes;
  final List<String> avertissements;
  final List<EtapeChargement> etapes;
  final Map<String, String> explications;
}

/// Résultat complet d'un calcul — miroir de la sortie de
/// `api.engine_adapters.construire_resultat_calcul`.
class ResultatCalcul {
  const ResultatCalcul({
    required this.affectation,
    required this.blocsNonAffectes,
    required this.camionsUtilises,
    required this.alertesAffectation,
    required this.plans,
  });

  factory ResultatCalcul.depuisJson(
    Map<String, dynamic> json,
  ) => ResultatCalcul(
    affectation: Map<String, String>.from(json['affectation'] as Map),
    blocsNonAffectes: List<String>.from(json['blocs_non_affectes'] as List),
    camionsUtilises: List<String>.from(json['camions_utilises'] as List),
    alertesAffectation: List<String>.from(json['alertes_affectation'] as List),
    plans: (json['plans'] as Map<String, dynamic>).map(
      (id, valeur) =>
          MapEntry(id, PlanCamion.depuisJson(valeur as Map<String, dynamic>)),
    ),
  );

  final Map<String, String> affectation;
  final List<String> blocsNonAffectes;
  final List<String> camionsUtilises;
  final List<String> alertesAffectation;
  final Map<String, PlanCamion> plans;
}

class Calcul {
  const Calcul({
    required this.id,
    required this.statut,
    this.missionId,
    required this.camionIds,
    required this.blocIds,
    required this.margeCm,
    required this.margeVolumeRatio,
    required this.resultat,
    required this.creeLe,
  });

  factory Calcul.depuisJson(Map<String, dynamic> json) => Calcul(
    id: json['id'] as String,
    statut: StatutCalcul.depuisValeur(json['statut'] as String),
    missionId: json['mission_id'] as String?,
    camionIds: List<String>.from(json['camion_ids'] as List),
    blocIds: List<String>.from(json['bloc_ids'] as List),
    margeCm: (json['marge_cm'] as num).toDouble(),
    margeVolumeRatio: (json['marge_volume_ratio'] as num).toDouble(),
    resultat: ResultatCalcul.depuisJson(
      json['resultat'] as Map<String, dynamic>,
    ),
    creeLe: DateTime.parse(json['cree_le'] as String),
  );

  final String id;
  final StatutCalcul statut;
  final String? missionId;
  final List<String> camionIds;
  final List<String> blocIds;
  final double margeCm;
  final double margeVolumeRatio;
  final ResultatCalcul resultat;
  final DateTime creeLe;
}
