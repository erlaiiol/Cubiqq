enum TypeTache {
  chargement('chargement', 'Chargement'),
  depot('depot', 'Dépôt'),
  recuperation('recuperation', 'Récupération'),
  dechargement('dechargement', 'Déchargement');

  const TypeTache(this.valeur, this.libelle);
  final String valeur;
  final String libelle;

  bool get necessiteUnArret => this == depot || this == recuperation;

  static TypeTache depuisValeur(String valeur) =>
      TypeTache.values.firstWhere((t) => t.valeur == valeur);
}

/// Miroir Dart de `api.schemas.TacheLecture` — l'unité de travail concrète d'un trajet :
/// charger le camion, déposer ou récupérer des blocs à un arrêt, ou décharger le camion (voir
/// docs/phase/phase-6-missions-trajets.md). Un arrêt est obligatoire pour un
/// dépôt/une récupération, absent pour un chargement/déchargement (fait au dépôt).
class Tache {
  const Tache({
    this.id,
    required this.trajetId,
    required this.typeTache,
    required this.rang,
    required this.camionId,
    this.arretId,
    this.blocIds = const [],
    this.supprimeLe,
    this.avertissementsStock = const [],
    this.avertissementsRessources = const [],
  });

  factory Tache.depuisJson(Map<String, dynamic> json) => Tache(
    id: json['id'] as String,
    trajetId: json['trajet_id'] as String,
    typeTache: TypeTache.depuisValeur(json['type_tache'] as String),
    rang: json['rang'] as int,
    camionId: json['camion_id'] as String,
    arretId: json['arret_id'] as String?,
    blocIds: List<String>.from(json['bloc_ids'] as List? ?? const []),
    supprimeLe: json['supprime_le'] != null
        ? DateTime.parse(json['supprime_le'] as String)
        : null,
    avertissementsStock: List<String>.from(
      json['avertissements_stock'] as List? ?? const [],
    ),
    avertissementsRessources: List<String>.from(
      json['avertissements_ressources'] as List? ?? const [],
    ),
  );

  final String? id;
  final String trajetId;
  final TypeTache typeTache;
  final int rang;
  final String camionId;
  final String? arretId;
  final List<String> blocIds;
  final DateTime? supprimeLe;

  /// Voir docs/phase/phase-18-disponibilite-stock-produit.md — calculé par le serveur à la
  /// création/modification d'une tâche de dépôt, jamais persisté ni renvoyé par un `GET`.
  /// Informatif uniquement, jamais un motif de rejet.
  final List<String> avertissementsStock;

  /// Voir docs/phase/phase-31-aptitude-disponibilite-ressources.md — camion en
  /// maintenance/hors service, ou exécutant indisponible/habilitation expirée. Même principe
  /// que `avertissementsStock` : jamais persisté, jamais un motif de rejet.
  final List<String> avertissementsRessources;

  bool get estALaCorbeille => supprimeLe != null;

  Map<String, dynamic> versJsonEcriture() => {
    'trajet_id': trajetId,
    'type_tache': typeTache.valeur,
    'rang': rang,
    'camion_id': camionId,
    if (arretId != null) 'arret_id': arretId,
    'bloc_ids': blocIds,
  };
}
