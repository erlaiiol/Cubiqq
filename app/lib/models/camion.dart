/// Miroir Dart de `engine.models.Essieu` / `api.schemas.Essieu` — voir phase 9. Jamais une
/// contrainte bloquante, seulement une préférence d'optimisation et un avertissement
/// informatif : la réalité terrain reste toujours plus souple qu'une estimation théorique.
class Essieu {
  const Essieu({required this.positionCm, required this.chargeMaxKg});

  factory Essieu.depuisJson(Map<String, dynamic> json) => Essieu(
    positionCm: (json['position_cm'] as num).toDouble(),
    chargeMaxKg: (json['charge_max_kg'] as num).toDouble(),
  );

  final double positionCm;
  final double chargeMaxKg;

  Map<String, dynamic> versJsonEcriture() => {
    'position_cm': positionCm,
    'charge_max_kg': chargeMaxKg,
  };
}

/// Voir docs/phase/phase-31-aptitude-disponibilite-ressources.md — un camion `enMaintenance`/
/// `horsService` reste consultable (historique) mais ne doit plus être proposé comme candidat
/// à une nouvelle tâche/planification automatique (voir `CamionsProvider.disponibles`) — jamais
/// un blocage dur, une affectation malgré tout produit seulement un avertissement informatif
/// (`Tache.avertissementsRessources`/`Mission.avertissementsRessources`).
enum StatutCamion {
  enService('en_service', 'En service'),
  enMaintenance('en_maintenance', 'En maintenance'),
  horsService('hors_service', 'Hors service');

  const StatutCamion(this.valeur, this.libelle);
  final String valeur;
  final String libelle;

  static StatutCamion depuisValeur(String valeur) =>
      StatutCamion.values.firstWhere((s) => s.valeur == valeur);
}

/// Miroir Dart de `engine.models.Camion` / `api.schemas.CamionLecture` — dimensions en cm,
/// poids en kg, volume en m3 (voir engine/models.py).
class Camion {
  const Camion({
    this.id,
    required this.nom,
    required this.longueurIntCm,
    required this.largeurIntCm,
    required this.hauteurIntCm,
    required this.largeurPorteCm,
    required this.hauteurPorteCm,
    required this.poidsMaxKg,
    this.statut = StatutCamion.enService,
    this.contraintes = const [],
    this.contraintesEssieux = const [],
    this.essieux = const [],
    this.volumeUtileM3,
  });

  factory Camion.depuisJson(Map<String, dynamic> json) => Camion(
    id: json['id'] as String,
    nom: json['nom'] as String,
    longueurIntCm: (json['longueur_int_cm'] as num).toDouble(),
    largeurIntCm: (json['largeur_int_cm'] as num).toDouble(),
    hauteurIntCm: (json['hauteur_int_cm'] as num).toDouble(),
    largeurPorteCm: (json['largeur_porte_cm'] as num).toDouble(),
    hauteurPorteCm: (json['hauteur_porte_cm'] as num).toDouble(),
    poidsMaxKg: (json['poids_max_kg'] as num).toDouble(),
    statut: StatutCamion.depuisValeur(json['statut'] as String),
    contraintes: List<String>.from(json['contraintes'] as List? ?? const []),
    contraintesEssieux: List<String>.from(
      json['contraintes_essieux'] as List? ?? const [],
    ),
    essieux: (json['essieux'] as List? ?? const [])
        .map((e) => Essieu.depuisJson(e as Map<String, dynamic>))
        .toList(),
    volumeUtileM3: (json['volume_utile_m3'] as num?)?.toDouble(),
  );

  final String? id;
  final String nom;
  final double longueurIntCm;
  final double largeurIntCm;
  final double hauteurIntCm;
  final double largeurPorteCm;
  final double hauteurPorteCm;
  final double poidsMaxKg;
  final StatutCamion statut;
  final List<String> contraintes;
  final List<String> contraintesEssieux;
  final List<Essieu> essieux;
  final double? volumeUtileM3;

  Map<String, dynamic> versJsonEcriture() => {
    'nom': nom,
    'longueur_int_cm': longueurIntCm,
    'largeur_int_cm': largeurIntCm,
    'hauteur_int_cm': hauteurIntCm,
    'largeur_porte_cm': largeurPorteCm,
    'hauteur_porte_cm': hauteurPorteCm,
    'poids_max_kg': poidsMaxKg,
    'statut': statut.valeur,
    'contraintes': contraintes,
    'contraintes_essieux': contraintesEssieux,
    'essieux': essieux.map((e) => e.versJsonEcriture()).toList(),
    if (volumeUtileM3 != null) 'volume_utile_m3': volumeUtileM3,
  };
}
