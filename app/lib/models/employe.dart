/// Miroir Dart de `api.schemas.EmployeLecture` — une personne affectée à une mission,
/// distincte des comptes utilisateurs de l'app (voir
/// docs/phase/phase-6-missions-trajets.md).
class Employe {
  const Employe({this.id, required this.nom, this.telephone, this.supprimeLe});

  factory Employe.depuisJson(Map<String, dynamic> json) => Employe(
    id: json['id'] as String,
    nom: json['nom'] as String,
    telephone: json['telephone'] as String?,
    supprimeLe: json['supprime_le'] != null
        ? DateTime.parse(json['supprime_le'] as String)
        : null,
  );

  final String? id;
  final String nom;
  // Voir docs/phase/phase-31-aptitude-disponibilite-ressources.md — sur `Employe`, pas sur le
  // compte `Utilisateur` (qui peut être un compte synthétique partagé, pas une vraie personne).
  final String? telephone;
  final DateTime? supprimeLe;

  bool get estALaCorbeille => supprimeLe != null;

  Map<String, dynamic> versJsonEcriture() => {
    'nom': nom,
    if (telephone != null && telephone!.isNotEmpty) 'telephone': telephone,
  };
}
