import '../models/bloc.dart';
import '../models/calcul.dart';
import '../models/camion.dart';

/// Taux de remplissage (poids/volume) d'un camion à une étape donnée du rejeu (voir
/// docs/phase/phase-22-remplissage-camion-visualise.md) — calculé côté client à partir de
/// données déjà chargées (aucun appel réseau supplémentaire). Repli sur les dimensions brutes
/// quand `volumeUtileM3`/`volumeM3` n'est pas renseigné, même esprit que
/// `LocalDemoHttpClient._volumeCamion`/`_volumeBloc`.
class TauxRemplissage {
  const TauxRemplissage({
    required this.poidsKg,
    required this.poidsMaxKg,
    required this.volumeM3,
    required this.volumeUtileM3,
  });

  final double poidsKg;
  final double poidsMaxKg;
  final double volumeM3;
  final double volumeUtileM3;

  double get ratioPoids => poidsMaxKg > 0 ? poidsKg / poidsMaxKg : 0.0;
  double get ratioVolume => volumeUtileM3 > 0 ? volumeM3 / volumeUtileM3 : 0.0;
}

double _volumeBloc(Bloc bloc) =>
    bloc.volumeM3 ?? (bloc.longueurCm * bloc.largeurCm * bloc.hauteurCm) / 1e6;

double _volumeCamion(Camion camion) =>
    camion.volumeUtileM3 ??
    (camion.longueurIntCm * camion.largeurIntCm * camion.hauteurIntCm) / 1e6;

TauxRemplissage calculerTauxRemplissage({
  required EtapeChargement etape,
  required Map<String, Bloc> blocsParId,
  required Camion camion,
}) {
  var poids = 0.0;
  var volume = 0.0;
  for (final blocId in etape.blocsABord) {
    final bloc = blocsParId[blocId];
    if (bloc == null) continue;
    poids += bloc.poidsKg;
    volume += _volumeBloc(bloc);
  }
  return TauxRemplissage(
    poidsKg: poids,
    poidsMaxKg: camion.poidsMaxKg,
    volumeM3: volume,
    volumeUtileM3: _volumeCamion(camion),
  );
}
