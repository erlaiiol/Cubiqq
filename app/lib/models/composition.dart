/// Une ligne de la composition d'un bloc : `quantite` unités de `produitId` (voir
/// docs/phase/phase-17-produits-et-boites.md) — miroir Dart de
/// `api.schemas.LigneCompositionBloc`.
class LigneComposition {
  const LigneComposition({required this.produitId, required this.quantite});

  factory LigneComposition.depuisJson(Map<String, dynamic> json) =>
      LigneComposition(
        produitId: json['produit_id'] as String,
        quantite: json['quantite'] as int,
      );

  final String produitId;
  final int quantite;

  Map<String, dynamic> versJson() => {
    'produit_id': produitId,
    'quantite': quantite,
  };
}

/// Combien de boîtes d'un type donné l'estimation retient pour un produit — purement
/// informatif (voir `POST /blocs/estimer-composition`), jamais persisté.
class AllocationBoite {
  const AllocationBoite({
    required this.boiteId,
    required this.produitId,
    required this.nombreBoites,
  });

  factory AllocationBoite.depuisJson(Map<String, dynamic> json) => AllocationBoite(
    boiteId: json['boite_id'] as String,
    produitId: json['produit_id'] as String,
    nombreBoites: json['nombre_boites'] as int,
  );

  final String boiteId;
  final String produitId;
  final int nombreBoites;
}

/// Résultat de `POST /blocs/estimer-composition` — pré-remplit un formulaire de bloc, jamais
/// une vérité imposée (voir docs/phase/phase-17-produits-et-boites.md).
class EstimationComposition {
  const EstimationComposition({
    required this.longueurCm,
    required this.largeurCm,
    required this.hauteurCm,
    required this.poidsKg,
    required this.allocations,
    required this.avertissements,
  });

  factory EstimationComposition.depuisJson(Map<String, dynamic> json) =>
      EstimationComposition(
        longueurCm: (json['longueur_cm'] as num).toDouble(),
        largeurCm: (json['largeur_cm'] as num).toDouble(),
        hauteurCm: (json['hauteur_cm'] as num).toDouble(),
        poidsKg: (json['poids_kg'] as num).toDouble(),
        allocations: (json['allocations'] as List)
            .map((e) => AllocationBoite.depuisJson(e as Map<String, dynamic>))
            .toList(),
        avertissements: List<String>.from(json['avertissements'] as List),
      );

  final double longueurCm;
  final double largeurCm;
  final double hauteurCm;
  final double poidsKg;
  final List<AllocationBoite> allocations;
  final List<String> avertissements;
}
