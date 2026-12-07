/// Miroir Dart de `api.schemas.ProduitLecture` (voir
/// docs/phase/phase-17-produits-et-boites.md) — dimensions/poids toujours unitaires,
/// indépendamment de tout conditionnement en boîte.
class Produit {
  const Produit({
    this.id,
    required this.nom,
    required this.poidsUnitaireKg,
    required this.longueurCm,
    required this.largeurCm,
    required this.hauteurCm,
    required this.stockTotal,
    required this.prixAchatUnitaireEur,
    required this.prixVenteUnitaireEur,
    this.supprimeLe,
  });

  factory Produit.depuisJson(Map<String, dynamic> json) => Produit(
    id: json['id'] as String,
    nom: json['nom'] as String,
    poidsUnitaireKg: (json['poids_unitaire_kg'] as num).toDouble(),
    longueurCm: (json['longueur_cm'] as num).toDouble(),
    largeurCm: (json['largeur_cm'] as num).toDouble(),
    hauteurCm: (json['hauteur_cm'] as num).toDouble(),
    stockTotal: json['stock_total'] as int,
    prixAchatUnitaireEur: (json['prix_achat_unitaire_eur'] as num).toDouble(),
    prixVenteUnitaireEur: (json['prix_vente_unitaire_eur'] as num).toDouble(),
    supprimeLe: json['supprime_le'] != null
        ? DateTime.parse(json['supprime_le'] as String)
        : null,
  );

  final String? id;
  final String nom;
  final double poidsUnitaireKg;
  final double longueurCm;
  final double largeurCm;
  final double hauteurCm;
  final int stockTotal;
  // Distincts depuis docs/phase/phase-32-couts-exploitation-marge.md — un seul champ avant
  // ne permettait aucune marge commerciale.
  final double prixAchatUnitaireEur;
  final double prixVenteUnitaireEur;
  final DateTime? supprimeLe;

  bool get estALaCorbeille => supprimeLe != null;

  Map<String, dynamic> versJsonEcriture() => {
    'nom': nom,
    'poids_unitaire_kg': poidsUnitaireKg,
    'longueur_cm': longueurCm,
    'largeur_cm': largeurCm,
    'hauteur_cm': hauteurCm,
    'stock_total': stockTotal,
    'prix_achat_unitaire_eur': prixAchatUnitaireEur,
    'prix_vente_unitaire_eur': prixVenteUnitaireEur,
  };
}
