/// Miroir Dart de `api.schemas.ArretLecture` — un lieu/étape d'un trajet, avec un rang de
/// passage. Un même arrêt peut porter plusieurs tâches (ex. dépôt et récupération au même
/// endroit) — voir docs/phase/phase-6-missions-trajets.md.
class Arret {
  const Arret({
    this.id,
    required this.trajetId,
    required this.libelle,
    required this.rang,
    this.lieuId,
    this.supprimeLe,
  });

  factory Arret.depuisJson(Map<String, dynamic> json) => Arret(
    id: json['id'] as String,
    trajetId: json['trajet_id'] as String,
    libelle: json['libelle'] as String,
    rang: json['rang'] as int,
    lieuId: json['lieu_id'] as String?,
    supprimeLe: json['supprime_le'] != null
        ? DateTime.parse(json['supprime_le'] as String)
        : null,
  );

  final String? id;
  final String trajetId;
  final String libelle;
  final int rang;
  // Rattachement optionnel à un lieu formel (voir
  // docs/phase/phase-28-clients-contraintes-trajet.md) — `libelle` ci-dessus reste utilisable
  // en secours tant qu'aucun lieu n'a été créé pour cet emplacement. Aucun écran ne permet
  // encore de le renseigner ici (voir `lib/models/lieu.dart`), round-trip uniquement.
  final String? lieuId;
  final DateTime? supprimeLe;

  bool get estALaCorbeille => supprimeLe != null;

  Map<String, dynamic> versJsonEcriture() => {
    'trajet_id': trajetId,
    'libelle': libelle,
    'rang': rang,
    'lieu_id': lieuId,
  };
}
