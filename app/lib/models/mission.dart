enum StatutMission {
  planifiee('planifiee', 'Planifiée'),
  enCours('en_cours', 'En cours'),
  terminee('terminee', 'Terminée');

  const StatutMission(this.valeur, this.libelle);
  final String valeur;
  final String libelle;

  static StatutMission depuisValeur(String valeur) =>
      StatutMission.values.firstWhere((s) => s.valeur == valeur);
}

/// Miroir Dart de `api.schemas.MissionLecture` — un ou plusieurs employés affectés à un ou
/// plusieurs trajets, rattachés à une journée (voir
/// docs/phase/phase-6-missions-trajets.md). Pas de flotte de camions ici : les camions se
/// rattachent aux tâches individuelles (voir `Tache.camionId`), pas à la mission globale.
class Mission {
  const Mission({
    this.id,
    required this.nom,
    required this.journeeId,
    required this.employeIds,
    this.statut = StatutMission.planifiee,
    this.supprimeLe,
    this.valeurTotaleEur = 0.0,
    this.avertissementsRessources = const [],
  });

  factory Mission.depuisJson(Map<String, dynamic> json) => Mission(
    id: json['id'] as String,
    nom: json['nom'] as String,
    journeeId: json['journee_id'] as String,
    employeIds: List<String>.from(json['employe_ids'] as List),
    statut: StatutMission.depuisValeur(json['statut'] as String),
    supprimeLe: json['supprime_le'] != null
        ? DateTime.parse(json['supprime_le'] as String)
        : null,
    valeurTotaleEur: (json['valeur_totale_eur'] as num?)?.toDouble() ?? 0.0,
    avertissementsRessources: List<String>.from(
      json['avertissements_ressources'] as List? ?? const [],
    ),
  );

  final String? id;
  final String nom;
  final String journeeId;
  final List<String> employeIds;
  final StatutMission statut;
  final DateTime? supprimeLe;
  // Calculé par le serveur (voir
  // docs/phase/phase-20-prix-produits-boites-valorisation.md), jamais envoyé en écriture.
  final double valeurTotaleEur;
  // Voir docs/phase/phase-31-aptitude-disponibilite-ressources.md — employé affecté
  // indisponible ou dont une habilitation a expiré à la date de la journée de la mission.
  // Informatif uniquement, jamais un motif de rejet.
  final List<String> avertissementsRessources;

  bool get estALaCorbeille => supprimeLe != null;

  Map<String, dynamic> versJsonEcriture() => {
    'nom': nom,
    'journee_id': journeeId,
    'employe_ids': employeIds,
  };
}
