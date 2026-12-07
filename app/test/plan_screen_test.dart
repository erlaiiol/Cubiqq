import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/models/calcul.dart';
import 'package:cubiqq/screens/plan_screen.dart';
import 'package:cubiqq/state/blocs_provider.dart';
import 'package:cubiqq/state/camions_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

const _svgMinimal =
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"></svg>';
const _jsonHeaders = {'content-type': 'application/json'};

/// Le contenu de l'écran (segmented control + vue + ordre de chargement + alertes) dépasse
/// la taille de surface de test par défaut (800×600) : sans un viewport plus grand, la
/// ListView (une sliver list) ne construit même pas les éléments hors écran, qui restent
/// alors introuvables par les finders bien qu'ils existent dans les données.
void _agrandirViewport(WidgetTester tester) {
  tester.view.physicalSize = const Size(800, 3200);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
}

/// `PlanScreen` charge désormais aussi les blocs (voir
/// docs/phase/phase-22-remplissage-camion-visualise.md, jauge de remplissage) — un
/// `BlocsProvider` doit toujours être fourni, sinon `context.watch<BlocsProvider>()` lève une
/// `ProviderNotFoundException`. Répond `[]` par défaut pour `/blocs` (et `/camions`) : les
/// tests qui n'ont pas besoin de vraies données n'ont pas à les fournir.
http.Client _mockClientAvecBlocsEtCamionsVides() => MockClient((request) async {
  if (request.url.path == '/blocs' || request.url.path == '/camions') {
    return http.Response('[]', 200, headers: _jsonHeaders);
  }
  return http.Response(
    _svgMinimal,
    200,
    headers: {'content-type': 'image/svg+xml'},
  );
});

Calcul _calculDeTest() {
  final positions = {
    'BLOC-1': const PositionBloc(
      xCm: 0,
      yCm: 0,
      zCm: 0,
      longueurCm: 100,
      largeurCm: 100,
      hauteurCm: 100,
    ),
    'BLOC-2': const PositionBloc(
      xCm: 100,
      yCm: 0,
      zCm: 0,
      longueurCm: 100,
      largeurCm: 100,
      hauteurCm: 100,
    ),
  };
  final plan = PlanCamion(
    faisable: true,
    positions: positions,
    ordreChargement: const ['BLOC-1', 'BLOC-2'],
    sequenceChargement: const [
      '1. Charger BLOC-1 en position (x=0cm, y=0cm, z=0cm)',
      '2. Charger BLOC-2 en position (x=100cm, y=0cm, z=0cm)',
    ],
    couleurs: const {'BLOC-1': '#8FA6C9', 'BLOC-2': '#C9A0B1'},
    alertes: const [],
  );
  final resultat = ResultatCalcul(
    affectation: const {'BLOC-1': 'CAMION-1', 'BLOC-2': 'CAMION-1'},
    blocsNonAffectes: const [],
    camionsUtilises: const ['CAMION-1'],
    alertesAffectation: const ['Surcharge de volume prévue sur CAMION-2.'],
    plans: {'CAMION-1': plan},
  );
  return Calcul(
    id: 'CALCUL-1',
    statut: StatutCalcul.succes,
    camionIds: const ['CAMION-1'],
    blocIds: const ['BLOC-1', 'BLOC-2'],
    margeCm: 2.0,
    margeVolumeRatio: 0.97,
    resultat: resultat,
    creeLe: DateTime(2026, 1, 1),
  );
}

Calcul _calculAvecEtapes() {
  final positions = {
    'BLOC-1': const PositionBloc(
      xCm: 0,
      yCm: 0,
      zCm: 0,
      longueurCm: 100,
      largeurCm: 100,
      hauteurCm: 100,
    ),
    'BLOC-2': const PositionBloc(
      xCm: 100,
      yCm: 0,
      zCm: 0,
      longueurCm: 100,
      largeurCm: 100,
      hauteurCm: 100,
    ),
  };
  final plan = PlanCamion(
    faisable: true,
    positions: positions,
    ordreChargement: const ['BLOC-1', 'BLOC-2'],
    sequenceChargement: const [
      '1. Charger BLOC-1 en position (x=0cm, y=0cm, z=0cm)',
      '2. Charger BLOC-2 en position (x=100cm, y=0cm, z=0cm)',
    ],
    couleurs: const {'BLOC-1': '#8FA6C9', 'BLOC-2': '#C9A0B1'},
    alertes: const [],
    avertissements: const [
      'Estimation indicative : le bloc BLOC-1 devra probablement être déplacé pour libérer '
          'BLOC-2, qui reste à bord plus longtemps.',
    ],
    etapes: const [
      EtapeChargement(libelle: 'Chargement', blocsABord: ['BLOC-1', 'BLOC-2']),
      EtapeChargement(
        libelle: 'Client Lyon',
        arretId: 'ARRET-1',
        blocsABord: ['BLOC-2'],
      ),
    ],
    explications: const {
      'BLOC-1': 'Positionné au fond du camion pour maximiser le remplissage.',
      'BLOC-2': 'Positionné côté porte pour maximiser le remplissage.',
    },
  );
  final resultat = ResultatCalcul(
    affectation: const {'BLOC-1': 'CAMION-1', 'BLOC-2': 'CAMION-1'},
    blocsNonAffectes: const [],
    camionsUtilises: const ['CAMION-1'],
    alertesAffectation: const [],
    plans: {'CAMION-1': plan},
  );
  return Calcul(
    id: 'CALCUL-2',
    statut: StatutCalcul.succes,
    camionIds: const ['CAMION-1'],
    blocIds: const ['BLOC-1', 'BLOC-2'],
    margeCm: 2.0,
    margeVolumeRatio: 0.97,
    resultat: resultat,
    creeLe: DateTime(2026, 1, 1),
  );
}

void main() {
  testWidgets(
    'la consultation du plan affiche les vues, l\'ordre de chargement et les alertes',
    (tester) async {
      final client = ApiClient(
        baseUrl: 'http://test.local',
        httpClient: _mockClientAvecBlocsEtCamionsVides(),
      );
      final repository = CubiqqRepository(client);
      final camionsProvider = CamionsProvider(repository);
      _agrandirViewport(tester);

      await tester.pumpWidget(
        MultiProvider(
          providers: [
            Provider.value(value: repository),
            ChangeNotifierProvider.value(value: camionsProvider),
            ChangeNotifierProvider(create: (_) => BlocsProvider(repository)),
          ],
          child: MaterialApp(home: PlanScreen(calcul: _calculDeTest())),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.text('Vue dessus'), findsOneWidget);
      expect(find.text('Vue arrière'), findsOneWidget);
      expect(find.textContaining('Charger BLOC-1'), findsOneWidget);
      expect(find.textContaining('Charger BLOC-2'), findsOneWidget);
      expect(
        find.text('Surcharge de volume prévue sur CAMION-2.'),
        findsOneWidget,
      );
      expect(find.text('Voir en 3D'), findsOneWidget);
      // Pas d'étapes sur ce calcul (ad hoc, sans mission) — pas de sélecteur de rejeu.
      expect(find.byIcon(Icons.chevron_right_rounded), findsNothing);
    },
  );

  testWidgets('changer de vue (dessus/arrière) ne fait pas planter l\'écran', (
    tester,
  ) async {
    final client = ApiClient(
      baseUrl: 'http://test.local',
      httpClient: _mockClientAvecBlocsEtCamionsVides(),
    );
    final repository = CubiqqRepository(client);
    _agrandirViewport(tester);

    await tester.pumpWidget(
      MultiProvider(
        providers: [
          Provider.value(value: repository),
          ChangeNotifierProvider(create: (_) => CamionsProvider(repository)),
          ChangeNotifierProvider(create: (_) => BlocsProvider(repository)),
        ],
        child: MaterialApp(home: PlanScreen(calcul: _calculDeTest())),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    await tester.tap(find.text('Vue arrière'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    expect(find.text('Vue arrière'), findsOneWidget);
  });

  testWidgets(
    'le rejeu par étape, les explications, les avertissements et la jauge de remplissage '
    'sont affichés (voir docs/phase/phase-11-rejeu-trajet.md et '
    'docs/phase/phase-22-remplissage-camion-visualise.md)',
    (tester) async {
      final client = ApiClient(
        baseUrl: 'http://test.local',
        httpClient: MockClient((request) async {
          if (request.url.path == '/camions') {
            return http.Response(
              jsonEncode([
                {
                  'id': 'CAMION-1',
                  'nom': 'CAMION-1',
                  'longueur_int_cm': 500.0,
                  'largeur_int_cm': 200.0,
                  'hauteur_int_cm': 200.0,
                  'largeur_porte_cm': 190.0,
                  'hauteur_porte_cm': 190.0,
                  'poids_max_kg': 1000.0,
                  'statut': 'en_service',
                  'volume_utile_m3': 10.0,
                },
              ]),
              200,
              headers: _jsonHeaders,
            );
          }
          if (request.url.path == '/blocs') {
            return http.Response(
              jsonEncode([
                {
                  'id': 'BLOC-1',
                  'identifiant': 'BLOC-1',
                  'type_mobilite': 'palette',
                  'longueur_cm': 100.0,
                  'largeur_cm': 100.0,
                  'hauteur_cm': 100.0,
                  'poids_kg': 100.0,
                  'volume_m3': 1.0,
                  'destination': 'Lyon',
                  'orientation_autorisee': true,
                  'empilable': false,
                  'fixation_contenu': 'sangle',
                  'statut': 'a_la_maison',
                  'supprime_le': null,
                },
                {
                  'id': 'BLOC-2',
                  'identifiant': 'BLOC-2',
                  'type_mobilite': 'palette',
                  'longueur_cm': 100.0,
                  'largeur_cm': 100.0,
                  'hauteur_cm': 100.0,
                  'poids_kg': 150.0,
                  'volume_m3': 2.0,
                  'destination': 'Lyon',
                  'orientation_autorisee': true,
                  'empilable': false,
                  'fixation_contenu': 'sangle',
                  'statut': 'a_la_maison',
                  'supprime_le': null,
                },
              ]),
              200,
              headers: _jsonHeaders,
            );
          }
          return http.Response(
            _svgMinimal,
            200,
            headers: {'content-type': 'image/svg+xml'},
          );
        }),
      );
      final repository = CubiqqRepository(client);
      _agrandirViewport(tester);

      // `PlanScreen` ne charge lui-même que les blocs (`BlocsProvider`, voir
      // `initState`) — les camions sont supposés déjà chargés par l'écran précédent (vrai
      // dans l'app réelle, l'onglet Camions les charge tôt) : on le simule ici en peuplant
      // `CamionsProvider` avant le `pumpWidget`.
      final camionsProvider = CamionsProvider(repository);
      await camionsProvider.charger();

      await tester.pumpWidget(
        MultiProvider(
          providers: [
            Provider.value(value: repository),
            ChangeNotifierProvider.value(value: camionsProvider),
            ChangeNotifierProvider(create: (_) => BlocsProvider(repository)),
          ],
          child: MaterialApp(home: PlanScreen(calcul: _calculAvecEtapes())),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));
      // `BlocsProvider` est chargé par `PlanScreen.initState` (`addPostFrameCallback`) — une
      // seconde passe laisse le future se résoudre.
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.text('Chargement'), findsOneWidget);
      expect(find.text('1 / 2'), findsOneWidget);
      // `_SectionTitre` affiche son titre en majuscules.
      expect(find.text('POURQUOI CE PLACEMENT ?'), findsOneWidget);
      expect(find.textContaining('maximiser le remplissage'), findsWidgets);
      expect(find.text('AVERTISSEMENTS'), findsOneWidget);
      expect(
        find.textContaining('devra probablement être déplacé'),
        findsOneWidget,
      );

      // Jauge de remplissage à l'étape "Chargement" (BLOC-1 + BLOC-2 à bord) : poids
      // 100+150=250/1000 kg (25 %), volume 1.0+2.0=3.0/10.0 m3 (30 %).
      expect(find.text('25 %  ·  250 / 1000 kg'), findsOneWidget);
      expect(find.text('30 %  ·  3.0 / 10.0 m3'), findsOneWidget);

      await tester.tap(find.byIcon(Icons.chevron_right_rounded));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.text('Client Lyon'), findsOneWidget);
      expect(find.text('2 / 2'), findsOneWidget);

      // Étape "Client Lyon" : seul BLOC-2 reste à bord (150 kg / 2.0 m3).
      expect(find.text('15 %  ·  150 / 1000 kg'), findsOneWidget);
      expect(find.text('20 %  ·  2.0 / 10.0 m3'), findsOneWidget);
    },
  );
}
