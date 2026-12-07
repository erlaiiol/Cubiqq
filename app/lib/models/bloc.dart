import 'composition.dart';

enum TypeMobilite {
  chariot4Roues('chariot_4_roues', 'Chariot 4 roues'),
  chariot2Roues('chariot_2_roues', 'Chariot 2 roues'),
  palette('palette', 'Palette'),
  porteManuellement('porte_manuellement', 'Porté manuellement');

  const TypeMobilite(this.valeur, this.libelle);
  final String valeur;
  final String libelle;

  static TypeMobilite depuisValeur(String valeur) =>
      TypeMobilite.values.firstWhere((t) => t.valeur == valeur);
}

enum FixationContenu {
  filme('filme', 'Filmé'),
  sangle('sangle', 'Sanglé'),
  stableSansFixation('stable_sans_fixation', 'Stable sans fixation');

  const FixationContenu(this.valeur, this.libelle);
  final String valeur;
  final String libelle;

  static FixationContenu depuisValeur(String valeur) =>
      FixationContenu.values.firstWhere((f) => f.valeur == valeur);
}

/// Voir docs/phase/phase-7-cycle-vie-blocs.md — piloté uniquement par le démarrage/la clôture
/// d'une mission, jamais réglable directement par l'utilisateur.
enum StatutBloc {
  aLaMaison('a_la_maison', 'À la maison'),
  enMission('en_mission', 'En mission'),
  depose('depose', 'Déposé');

  const StatutBloc(this.valeur, this.libelle);
  final String valeur;
  final String libelle;

  static StatutBloc depuisValeur(String valeur) =>
      StatutBloc.values.firstWhere((s) => s.valeur == valeur);
}

/// Miroir Dart de `engine.models.Bloc` / `api.schemas.BlocLecture` — dimensions en cm, poids
/// en kg, volume en m3 (voir engine/models.py).
class Bloc {
  const Bloc({
    this.id,
    required this.identifiant,
    required this.typeMobilite,
    required this.longueurCm,
    required this.largeurCm,
    required this.hauteurCm,
    required this.poidsKg,
    required this.destination,
    required this.orientationAutorisee,
    required this.empilable,
    this.chargeMaxSupporteeKg,
    required this.fixationContenu,
    this.contraintes = const [],
    this.volumeM3,
    this.camionId,
    this.lieuId,
    this.statut = StatutBloc.aLaMaison,
    this.supprimeLe,
    this.composition = const [],
    this.valeurTotaleEur = 0.0,
  });

  factory Bloc.depuisJson(Map<String, dynamic> json) => Bloc(
    id: json['id'] as String,
    identifiant: json['identifiant'] as String,
    typeMobilite: TypeMobilite.depuisValeur(json['type_mobilite'] as String),
    longueurCm: (json['longueur_cm'] as num).toDouble(),
    largeurCm: (json['largeur_cm'] as num).toDouble(),
    hauteurCm: (json['hauteur_cm'] as num).toDouble(),
    poidsKg: (json['poids_kg'] as num).toDouble(),
    destination: json['destination'] as String,
    orientationAutorisee: json['orientation_autorisee'] as bool,
    empilable: json['empilable'] as bool,
    chargeMaxSupporteeKg: (json['charge_max_supportee_kg'] as num?)?.toDouble(),
    fixationContenu: FixationContenu.depuisValeur(
      json['fixation_contenu'] as String,
    ),
    contraintes: List<String>.from(json['contraintes'] as List? ?? const []),
    volumeM3: (json['volume_m3'] as num?)?.toDouble(),
    camionId: json['camion_id'] as String?,
    lieuId: json['lieu_id'] as String?,
    statut: json['statut'] != null
        ? StatutBloc.depuisValeur(json['statut'] as String)
        : StatutBloc.aLaMaison,
    supprimeLe: json['supprime_le'] != null
        ? DateTime.parse(json['supprime_le'] as String)
        : null,
    composition: (json['composition'] as List? ?? const [])
        .map((e) => LigneComposition.depuisJson(e as Map<String, dynamic>))
        .toList(),
    valeurTotaleEur: (json['valeur_totale_eur'] as num?)?.toDouble() ?? 0.0,
  );

  final String? id;
  final String identifiant;
  final TypeMobilite typeMobilite;
  final double longueurCm;
  final double largeurCm;
  final double hauteurCm;
  final double poidsKg;
  final String destination;
  final bool orientationAutorisee;
  final bool empilable;
  final double? chargeMaxSupporteeKg;
  final FixationContenu fixationContenu;
  final List<String> contraintes;
  final double? volumeM3;
  final String? camionId;
  // Rattachement optionnel à un lieu formel — voir `Arret.lieuId`, même principe (secours par
  // `destination` texte libre, round-trip uniquement côté app mobile).
  final String? lieuId;
  final StatutBloc statut;
  final DateTime? supprimeLe;
  final List<LigneComposition> composition;
  // Calculé par le serveur à partir de `composition` (voir
  // docs/phase/phase-20-prix-produits-boites-valorisation.md), jamais envoyé en écriture.
  final double valeurTotaleEur;

  bool get estALaCorbeille => supprimeLe != null;

  Map<String, dynamic> versJsonEcriture() => {
    'identifiant': identifiant,
    'type_mobilite': typeMobilite.valeur,
    'longueur_cm': longueurCm,
    'largeur_cm': largeurCm,
    'hauteur_cm': hauteurCm,
    'poids_kg': poidsKg,
    'destination': destination,
    'orientation_autorisee': orientationAutorisee,
    'empilable': empilable,
    if (chargeMaxSupporteeKg != null)
      'charge_max_supportee_kg': chargeMaxSupporteeKg,
    'fixation_contenu': fixationContenu.valeur,
    'contraintes': contraintes,
    if (volumeM3 != null) 'volume_m3': volumeM3,
    if (camionId != null) 'camion_id': camionId,
    if (lieuId != null) 'lieu_id': lieuId,
    'composition': composition.map((l) => l.versJson()).toList(),
  };
}
