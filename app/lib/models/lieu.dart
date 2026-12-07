/// Miroir Dart de `api.schemas.LieuLecture` (voir
/// docs/phase/phase-28-clients-contraintes-trajet.md) — l'emplacement physique où on
/// livre/récupère, la destination réelle rattachée à un [Arret]/`Bloc` via `lieu_id`.
///
/// Lecture seule côté app mobile à ce stade : aucun écran ne permet encore de créer/modifier
/// un lieu (la gestion des clients/lieux est prévue côté app web manager, voir
/// docs/phase/phase-35-app-web-fondations.md) — seules les contraintes sont affichées comme
/// avertissement informatif sur l'écran d'un trajet (jamais bloquant pour le calcul).
class Lieu {
  const Lieu({
    required this.id,
    required this.nom,
    this.adresse,
    this.clientId,
    this.hauteurQuaiCm,
    this.tonnageMaxKg,
    this.gabaritMaxHauteurCm,
    this.gabaritMaxLargeurCm,
    this.typeRestrictionCirculation,
    this.zoneFaibleEmission,
    this.supprimeLe,
  });

  factory Lieu.depuisJson(Map<String, dynamic> json) => Lieu(
    id: json['id'] as String,
    nom: json['nom'] as String,
    adresse: json['adresse'] as String?,
    clientId: json['client_id'] as String?,
    hauteurQuaiCm: (json['hauteur_quai_cm'] as num?)?.toDouble(),
    tonnageMaxKg: (json['tonnage_max_kg'] as num?)?.toDouble(),
    gabaritMaxHauteurCm: (json['gabarit_max_hauteur_cm'] as num?)?.toDouble(),
    gabaritMaxLargeurCm: (json['gabarit_max_largeur_cm'] as num?)?.toDouble(),
    typeRestrictionCirculation: json['type_restriction_circulation'] as String?,
    zoneFaibleEmission: json['zone_faible_emission'] as bool?,
    supprimeLe: json['supprime_le'] != null
        ? DateTime.parse(json['supprime_le'] as String)
        : null,
  );

  final String id;
  final String nom;
  final String? adresse;
  // Rattachement optionnel à un Client relationnel (voir
  // docs/phase/phase-28-clients-contraintes-trajet.md) — ajouté en
  // docs/phase/phase-41-capture-terrain-validation-qr.md pour que l'écran de capture terrain
  // sache si une observation client (en plus d'une observation lieu) est possible depuis
  // l'arrêt en cours.
  final String? clientId;
  final double? hauteurQuaiCm;
  final double? tonnageMaxKg;
  final double? gabaritMaxHauteurCm;
  final double? gabaritMaxLargeurCm;
  final String? typeRestrictionCirculation;
  final bool? zoneFaibleEmission;
  final DateTime? supprimeLe;

  /// `true` si au moins une contrainte d'accès est renseignée — sert à décider d'afficher ou
  /// non l'avertissement (voir `TrajetDetailScreen`).
  bool get aDesContraintes =>
      hauteurQuaiCm != null ||
      tonnageMaxKg != null ||
      gabaritMaxHauteurCm != null ||
      gabaritMaxLargeurCm != null ||
      typeRestrictionCirculation != null ||
      zoneFaibleEmission == true;

  /// Résumé lisible des contraintes d'accès — toujours informatif, jamais une contrainte dure
  /// du moteur de placement (voir development-rules.md, "le calcul assiste, il ne bride
  /// jamais").
  List<String> get libellesContraintes => [
    if (hauteurQuaiCm != null) 'Hauteur de quai max ${hauteurQuaiCm!.toStringAsFixed(0)} cm',
    if (tonnageMaxKg != null) 'PL max ${tonnageMaxKg!.toStringAsFixed(0)} kg',
    if (gabaritMaxHauteurCm != null || gabaritMaxLargeurCm != null)
      'Gabarit max '
          '${gabaritMaxHauteurCm?.toStringAsFixed(0) ?? '?'} × '
          '${gabaritMaxLargeurCm?.toStringAsFixed(0) ?? '?'} cm',
    ?typeRestrictionCirculation,
    if (zoneFaibleEmission == true) 'Zone à faibles émissions',
  ];
}
