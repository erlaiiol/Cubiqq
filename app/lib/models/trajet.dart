/// Miroir Dart de `api.schemas.TrajetLecture` — une séquence ordonnée de tâches au sein
/// d'une mission (voir docs/phase/phase-6-missions-trajets.md).
class Trajet {
  const Trajet({
    this.id,
    required this.missionId,
    required this.nom,
    this.supprimeLe,
    this.valeurTotaleEur = 0.0,
  });

  factory Trajet.depuisJson(Map<String, dynamic> json) => Trajet(
    id: json['id'] as String,
    missionId: json['mission_id'] as String,
    nom: json['nom'] as String,
    supprimeLe: json['supprime_le'] != null
        ? DateTime.parse(json['supprime_le'] as String)
        : null,
    valeurTotaleEur: (json['valeur_totale_eur'] as num?)?.toDouble() ?? 0.0,
  );

  final String? id;
  final String missionId;
  final String nom;
  final DateTime? supprimeLe;
  // Calculé par le serveur (voir
  // docs/phase/phase-20-prix-produits-boites-valorisation.md), jamais envoyé en écriture.
  final double valeurTotaleEur;

  bool get estALaCorbeille => supprimeLe != null;

  Map<String, dynamic> versJsonEcriture() => {
    'mission_id': missionId,
    'nom': nom,
  };
}
