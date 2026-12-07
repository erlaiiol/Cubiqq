/// Miroir Dart de `api.schemas.JourneeLecture` — le temps alloué à la validation des tâches
/// des missions (voir docs/phase/phase-6-missions-trajets.md).
class Journee {
  const Journee({this.id, required this.date, this.supprimeLe});

  factory Journee.depuisJson(Map<String, dynamic> json) => Journee(
    id: json['id'] as String,
    date: DateTime.parse(json['date'] as String),
    supprimeLe: json['supprime_le'] != null
        ? DateTime.parse(json['supprime_le'] as String)
        : null,
  );

  final String? id;
  final DateTime date;
  final DateTime? supprimeLe;

  bool get estALaCorbeille => supprimeLe != null;

  Map<String, dynamic> versJsonEcriture() => {
    'date':
        '${date.year.toString().padLeft(4, '0')}-'
        '${date.month.toString().padLeft(2, '0')}-'
        '${date.day.toString().padLeft(2, '0')}',
  };
}
