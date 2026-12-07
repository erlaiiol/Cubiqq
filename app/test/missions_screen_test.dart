import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/screens/missions_screen.dart';
import 'package:cubiqq/state/auth_provider.dart';
import 'package:cubiqq/state/blocs_provider.dart';
import 'package:cubiqq/state/camions_provider.dart';
import 'package:cubiqq/state/employes_provider.dart';
import 'package:cubiqq/state/journees_provider.dart';
import 'package:cubiqq/state/missions_provider.dart';
import 'package:cubiqq/state/taches_provider.dart';
import 'package:cubiqq/state/trajets_provider.dart';
import 'package:cubiqq/theme.dart';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/test/test_flutter_secure_storage_platform.dart';
import 'package:flutter_secure_storage_platform_interface/flutter_secure_storage_platform_interface.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:provider/provider.dart';

const _journeeA = '11111111-1111-1111-1111-111111111111';
const _journeeB = '22222222-2222-2222-2222-222222222222';

Widget _envelopper(Widget enfant) {
  final client = ApiClient(
    baseUrl: 'http://test.local',
    httpClient: MockClient((request) async {
      if (request.url.path == '/journees') {
        return http.Response(
          jsonEncode([
            {'id': _journeeA, 'date': '2026-09-01', 'supprime_le': null},
            {'id': _journeeB, 'date': '2026-09-08', 'supprime_le': null},
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      }
      if (request.url.path == '/missions') {
        return http.Response(
          jsonEncode([
            {
              'id': 'mission-1',
              'nom': 'Tournée matin',
              'journee_id': _journeeA,
              'employe_ids': ['employe-1'],
              'statut': 'planifiee',
              'supprime_le': null,
            },
            {
              'id': 'mission-2',
              'nom': 'Tournée après-midi',
              'journee_id': _journeeB,
              'employe_ids': [],
              'statut': 'en_cours',
              'supprime_le': null,
            },
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      }
      return http.Response('{}', 200);
    }),
  );
  final repository = CubiqqRepository(client);
  return MultiProvider(
    providers: [
      Provider.value(value: repository),
      ChangeNotifierProvider(create: (_) => AuthProvider(repository)),
      ChangeNotifierProvider(create: (_) => JourneesProvider(repository)),
      ChangeNotifierProvider(create: (_) => EmployesProvider(repository)),
      ChangeNotifierProvider(create: (_) => MissionsProvider(repository)),
    ],
    child: MaterialApp(home: enfant),
  );
}

void main() {
  setUpAll(() async {
    await initializeDateFormatting('fr_FR');
  });

  testWidgets(
    'les missions sont groupées par journée avec leur badge de statut',
    (tester) async {
      await tester.pumpWidget(_envelopper(const MissionsScreen()));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.textContaining('1 septembre'), findsOneWidget);
      expect(find.textContaining('8 septembre'), findsOneWidget);
      expect(find.text('Tournée matin'), findsOneWidget);
      expect(find.text('Tournée après-midi'), findsOneWidget);
      expect(find.text('Planifiée'), findsOneWidget);
      expect(find.text('En cours'), findsOneWidget);
    },
  );

  testWidgets('aucune mission affiche un message plutôt qu\'un écran vide', (
    tester,
  ) async {
    final client = ApiClient(
      baseUrl: 'http://test.local',
      httpClient: MockClient((request) async {
        return http.Response('[]', 200);
      }),
    );
    final repository = CubiqqRepository(client);

    await tester.pumpWidget(
      MultiProvider(
        providers: [
          Provider.value(value: repository),
          ChangeNotifierProvider(create: (_) => AuthProvider(repository)),
          ChangeNotifierProvider(create: (_) => JourneesProvider(repository)),
          ChangeNotifierProvider(create: (_) => EmployesProvider(repository)),
          ChangeNotifierProvider(create: (_) => MissionsProvider(repository)),
        ],
        child: const MaterialApp(home: MissionsScreen()),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    expect(find.text('Aucune mission pour le moment.'), findsOneWidget);
  });

  testWidgets(
    'ouvrir le détail d\'une mission depuis la liste ne fige pas l\'app et permet de la '
    'démarrer (smoke test de navigation liste → détail, couvrait à l\'origine une collision '
    'de Hero entre FloatingActionButton sans heroTag explicite sur deux écrans empilés, voir '
    'docs/phase/phase-12-securite-fiabilite.md ; ces FAB manager ont été retirés en phase 37)',
    (tester) async {
      final client = ApiClient(
        baseUrl: 'http://test.local',
        httpClient: MockClient((request) async {
          if (request.url.path == '/auth/connexion') {
            return http.Response(
              jsonEncode({'access_token': 'jeton-test'}),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path == '/auth/moi') {
            return http.Response(
              jsonEncode({
                'id': 'utilisateur-1',
                'email': 'resp@cubiqq.app',
                'role': 'responsable_logistique',
                'marge_cm': null,
                'marge_volume_ratio': null,
              }),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path == '/journees') {
            return http.Response(
              jsonEncode([
                {'id': _journeeA, 'date': '2026-09-01', 'supprime_le': null},
              ]),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path == '/missions') {
            return http.Response(
              jsonEncode([
                {
                  'id': 'mission-1',
                  'nom': 'Tournée matin',
                  'journee_id': _journeeA,
                  'employe_ids': <String>[],
                  'statut': 'planifiee',
                  'supprime_le': null,
                },
              ]),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path == '/missions/mission-1/demarrer') {
            return http.Response(
              jsonEncode({
                'id': 'mission-1',
                'nom': 'Tournée matin',
                'journee_id': _journeeA,
                'employe_ids': <String>[],
                'statut': 'en_cours',
                'supprime_le': null,
              }),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response('[]', 200, headers: {
            'content-type': 'application/json',
          });
        }),
      );
      final repository = CubiqqRepository(client);
      // `AuthProvider.connecter` écrit le jeton via `FlutterSecureStorage`, qui sur ce host
      // tente sinon d'atteindre le vrai trousseau macOS même sous `flutter test` — remplacé par
      // le double en mémoire officiellement fourni par le paquet pour les tests.
      FlutterSecureStoragePlatform.instance = TestFlutterSecureStoragePlatform({});
      final authProvider = AuthProvider(repository);
      await authProvider.connecter('resp@cubiqq.app', 'mot-de-passe');

      await tester.pumpWidget(
        MultiProvider(
          providers: [
            Provider.value(value: repository),
            ChangeNotifierProvider.value(value: authProvider),
            ChangeNotifierProvider(create: (_) => JourneesProvider(repository)),
            ChangeNotifierProvider(create: (_) => EmployesProvider(repository)),
            ChangeNotifierProvider(create: (_) => MissionsProvider(repository)),
            ChangeNotifierProvider(create: (_) => TrajetsProvider(repository)),
            ChangeNotifierProvider(create: (_) => TachesProvider(repository)),
            ChangeNotifierProvider(create: (_) => CamionsProvider(repository)),
            ChangeNotifierProvider(create: (_) => BlocsProvider(repository)),
          ],
          // Le vrai thème de l'app, pas le thème Material par défaut : `buildCubiqqTheme()`
          // fixe `minimumSize: Size.fromHeight(...)` (largeur infinie, pensé pour les boutons
          // pleine largeur en bas de formulaire) sur `ElevatedButton`/`OutlinedButton` — un bug
          // réel (bouton "Démarrer" dans une Row) n'est reproductible qu'avec ce thème
          // appliqué ; le thème par défaut de `MaterialApp` masquait ce bug dans tous les
          // tests jusqu'ici.
          child: MaterialApp(theme: buildCubiqqTheme(), home: const MissionsScreen()),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      await tester.tap(find.text('Tournée matin'));
      // `pumpAndSettle` n'est pas fiable ici : un spinner indéterminé qui ne se résorbe
      // jamais (fournisseur bloqué en chargement) le fait aussi expirer, sans rapport avec
      // la collision de Hero recherchée — bornes explicites à la place (même piège déjà
      // rencontré et documenté pour cet écran).
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));
      expect(tester.takeException(), isNull);

      await tester.pump(const Duration(milliseconds: 300));
      expect(tester.takeException(), isNull);
      expect(
        find.byType(CircularProgressIndicator).evaluate().length,
        0,
        reason: 'l\'écran de détail devrait avoir fini de charger',
      );
      expect(find.text('Tournée matin'), findsWidgets);

      await tester.tap(find.text('Démarrer'));
      await tester.pump();
      expect(tester.takeException(), isNull);
    },
  );
}
