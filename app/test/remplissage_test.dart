import 'package:cubiqq/models/bloc.dart';
import 'package:cubiqq/models/calcul.dart';
import 'package:cubiqq/models/camion.dart';
import 'package:cubiqq/utils/remplissage.dart';
import 'package:flutter_test/flutter_test.dart';

Bloc _bloc({required String id, required double poidsKg, double? volumeM3}) => Bloc(
  id: id,
  identifiant: id,
  typeMobilite: TypeMobilite.palette,
  longueurCm: 100,
  largeurCm: 100,
  hauteurCm: 100,
  poidsKg: poidsKg,
  destination: 'Lyon',
  orientationAutorisee: true,
  empilable: false,
  fixationContenu: FixationContenu.sangle,
  volumeM3: volumeM3,
);

Camion _camion({double? volumeUtileM3}) => Camion(
  id: 'CAMION-1',
  nom: 'CAMION-1',
  longueurIntCm: 500,
  largeurIntCm: 200,
  hauteurIntCm: 200,
  largeurPorteCm: 190,
  hauteurPorteCm: 190,
  poidsMaxKg: 1000,
  volumeUtileM3: volumeUtileM3,
);

void main() {
  test('somme le poids/volume des blocs à bord et calcule les ratios', () {
    final blocs = {
      'B1': _bloc(id: 'B1', poidsKg: 100, volumeM3: 1.0),
      'B2': _bloc(id: 'B2', poidsKg: 150, volumeM3: 2.0),
    };
    const etape = EtapeChargement(libelle: 'Départ', blocsABord: ['B1', 'B2']);

    final taux = calculerTauxRemplissage(
      etape: etape,
      blocsParId: blocs,
      camion: _camion(volumeUtileM3: 10.0),
    );

    expect(taux.poidsKg, 250.0);
    expect(taux.volumeM3, 3.0);
    expect(taux.ratioPoids, 0.25);
    expect(taux.ratioVolume, 0.3);
  });

  test('ignore un bloc absent de blocsParId (référence obsolète)', () {
    const etape = EtapeChargement(libelle: 'Départ', blocsABord: ['INCONNU']);

    final taux = calculerTauxRemplissage(
      etape: etape,
      blocsParId: const {},
      camion: _camion(volumeUtileM3: 10.0),
    );

    expect(taux.poidsKg, 0.0);
    expect(taux.ratioPoids, 0.0);
  });

  test(
    'se replie sur les dimensions brutes quand volumeM3/volumeUtileM3 sont absents',
    () {
      final blocs = {
        'B1': _bloc(id: 'B1', poidsKg: 100), // volumeM3 non renseigné -> 1x1x1m = 1.0 m3
      };
      const etape = EtapeChargement(libelle: 'Départ', blocsABord: ['B1']);

      // Camion 500x200x200 cm sans volumeUtileM3 -> repli 500*200*200/1e6 = 20.0 m3.
      final taux = calculerTauxRemplissage(
        etape: etape,
        blocsParId: blocs,
        camion: _camion(),
      );

      expect(taux.volumeM3, 1.0);
      expect(taux.volumeUtileM3, 20.0);
    },
  );

  test('un taux au-dessus de 1.0 reflète une surcharge sans être plafonné', () {
    final blocs = {'B1': _bloc(id: 'B1', poidsKg: 5000, volumeM3: 1.0)};
    const etape = EtapeChargement(libelle: 'Départ', blocsABord: ['B1']);

    final taux = calculerTauxRemplissage(
      etape: etape,
      blocsParId: blocs,
      camion: _camion(volumeUtileM3: 10.0),
    );

    expect(taux.ratioPoids, 5.0);
  });
}
