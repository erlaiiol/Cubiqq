enum RoleUtilisateur {
  responsableLogistique('responsable_logistique'),
  employe('employe');

  const RoleUtilisateur(this.valeur);
  final String valeur;

  static RoleUtilisateur depuisValeur(String valeur) =>
      RoleUtilisateur.values.firstWhere((r) => r.valeur == valeur);
}

class Utilisateur {
  const Utilisateur({
    required this.id,
    required this.email,
    required this.role,
    required this.margeCm,
    required this.margeVolumeRatio,
  });

  factory Utilisateur.depuisJson(Map<String, dynamic> json) => Utilisateur(
    id: json['id'] as String,
    email: json['email'] as String,
    role: RoleUtilisateur.depuisValeur(json['role'] as String),
    margeCm: (json['marge_cm'] as num?)?.toDouble(),
    margeVolumeRatio: (json['marge_volume_ratio'] as num?)?.toDouble(),
  );

  final String id;
  final String email;
  final RoleUtilisateur role;
  final double? margeCm;
  final double? margeVolumeRatio;

  bool get peutEditer => role == RoleUtilisateur.responsableLogistique;

  // Voir docs/phase/phase-40-declaration-perte-produit.md — premier usage d'un rôle-gating
  // spécifique au rôle EMPLOYE (jusqu'ici seul `peutEditer`, réservé au manager, existait).
  bool get estEmploye => role == RoleUtilisateur.employe;
}
