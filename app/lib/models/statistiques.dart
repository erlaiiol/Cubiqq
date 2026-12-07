/// Miroirs Dart de `api.schemas.StatistiqueJournee`/`StatistiqueCamion`/`StatistiquesComptables`
/// (voir docs/phase/phase-21-statistiques-comptables.md) — agrégats comptables en lecture seule,
/// jamais envoyés en écriture.
class StatistiqueJournee {
  const StatistiqueJournee({
    required this.date,
    required this.nbMissions,
    required this.valeurTotaleEur,
    required this.poidsTotalKg,
  });

  factory StatistiqueJournee.depuisJson(Map<String, dynamic> json) => StatistiqueJournee(
    date: DateTime.parse(json['date'] as String),
    nbMissions: json['nb_missions'] as int,
    valeurTotaleEur: (json['valeur_totale_eur'] as num).toDouble(),
    poidsTotalKg: (json['poids_total_kg'] as num).toDouble(),
  );

  final DateTime date;
  final int nbMissions;
  final double valeurTotaleEur;
  final double poidsTotalKg;
}

/// Taux de remplissage moyen (0.0-1.0, peut dépasser 1.0 en cas de surcharge) sur les étapes de
/// rejeu des calculs de l'intervalle.
class StatistiqueCamion {
  const StatistiqueCamion({
    required this.camionId,
    required this.camionNom,
    required this.nbEtapes,
    required this.tauxRemplissagePoidsMoyen,
    required this.tauxRemplissageVolumeMoyen,
  });

  factory StatistiqueCamion.depuisJson(Map<String, dynamic> json) => StatistiqueCamion(
    camionId: json['camion_id'] as String,
    camionNom: json['camion_nom'] as String,
    nbEtapes: json['nb_etapes'] as int,
    tauxRemplissagePoidsMoyen: (json['taux_remplissage_poids_moyen'] as num).toDouble(),
    tauxRemplissageVolumeMoyen: (json['taux_remplissage_volume_moyen'] as num).toDouble(),
  );

  final String camionId;
  final String camionNom;
  final int nbEtapes;
  final double tauxRemplissagePoidsMoyen;
  final double tauxRemplissageVolumeMoyen;
}

class StatistiquesComptables {
  const StatistiquesComptables({required this.parJournee, required this.parCamion});

  factory StatistiquesComptables.depuisJson(Map<String, dynamic> json) => StatistiquesComptables(
    parJournee: (json['par_journee'] as List)
        .map((e) => StatistiqueJournee.depuisJson(e as Map<String, dynamic>))
        .toList(),
    parCamion: (json['par_camion'] as List)
        .map((e) => StatistiqueCamion.depuisJson(e as Map<String, dynamic>))
        .toList(),
  );

  final List<StatistiqueJournee> parJournee;
  final List<StatistiqueCamion> parCamion;
}
