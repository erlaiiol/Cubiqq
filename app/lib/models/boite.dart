/// Combien d'unités d'un produit une boîte peut contenir (voir
/// docs/phase/phase-17-produits-et-boites.md) — miroir Dart de `api.schemas.CapaciteBoite`.
class CapaciteBoite {
  const CapaciteBoite({required this.produitId, required this.quantiteMax});

  factory CapaciteBoite.depuisJson(Map<String, dynamic> json) => CapaciteBoite(
    produitId: json['produit_id'] as String,
    quantiteMax: json['quantite_max'] as int,
  );

  final String produitId;
  final int quantiteMax;

  Map<String, dynamic> versJson() => {
    'produit_id': produitId,
    'quantite_max': quantiteMax,
  };
}

/// Miroir Dart de `api.schemas.BoiteLecture` — un type de boîte de conditionnement, avec son
/// propre stock possédé, distinct du produit qu'elle contient.
class Boite {
  const Boite({
    this.id,
    required this.nom,
    required this.longueurCm,
    required this.largeurCm,
    required this.hauteurCm,
    required this.poidsKg,
    required this.stockTotal,
    required this.prixUnitaireEur,
    this.capacites = const [],
    this.supprimeLe,
  });

  factory Boite.depuisJson(Map<String, dynamic> json) => Boite(
    id: json['id'] as String,
    nom: json['nom'] as String,
    longueurCm: (json['longueur_cm'] as num).toDouble(),
    largeurCm: (json['largeur_cm'] as num).toDouble(),
    hauteurCm: (json['hauteur_cm'] as num).toDouble(),
    poidsKg: (json['poids_kg'] as num).toDouble(),
    stockTotal: json['stock_total'] as int,
    prixUnitaireEur: (json['prix_unitaire_eur'] as num).toDouble(),
    capacites: (json['capacites'] as List? ?? const [])
        .map((e) => CapaciteBoite.depuisJson(e as Map<String, dynamic>))
        .toList(),
    supprimeLe: json['supprime_le'] != null
        ? DateTime.parse(json['supprime_le'] as String)
        : null,
  );

  final String? id;
  final String nom;
  final double longueurCm;
  final double largeurCm;
  final double hauteurCm;
  final double poidsKg;
  final int stockTotal;
  final double prixUnitaireEur;
  final List<CapaciteBoite> capacites;
  final DateTime? supprimeLe;

  bool get estALaCorbeille => supprimeLe != null;

  Map<String, dynamic> versJsonEcriture() => {
    'nom': nom,
    'longueur_cm': longueurCm,
    'largeur_cm': largeurCm,
    'hauteur_cm': hauteurCm,
    'poids_kg': poidsKg,
    'stock_total': stockTotal,
    'prix_unitaire_eur': prixUnitaireEur,
    'capacites': capacites.map((c) => c.versJson()).toList(),
  };
}
