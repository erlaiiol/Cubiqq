import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/screens/home_shell.dart';
import 'package:cubiqq/state/arrets_provider.dart';
import 'package:cubiqq/state/auth_provider.dart';
import 'package:cubiqq/state/blocs_provider.dart';
import 'package:cubiqq/state/camions_provider.dart';
import 'package:cubiqq/state/employes_provider.dart';
import 'package:cubiqq/state/journees_provider.dart';
import 'package:cubiqq/state/missions_provider.dart';
import 'package:cubiqq/state/taches_provider.dart';
import 'package:cubiqq/state/trajets_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/test/test_flutter_secure_storage_platform.dart';
import 'package:flutter_secure_storage_platform_interface/flutter_secure_storage_platform_interface.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:provider/provider.dart';

const _journeeA = '11111111-1111-1111-1111-111111111111';

void main() {
  setUpAll(() async {
    await initializeDateFormatting('fr_FR');
  });

  testWidgets(
    'ouvrir le détail d\'une mission depuis l\'onglet Missions de la coquille principale ne '
    'fige pas l\'app (smoke test de navigation au travers de l\'`IndexedStack`, voir '
    'home_shell.dart — couvrait à l\'origine une collision de Hero entre '
    'FloatingActionButton sans heroTag explicite montés simultanément, voir '
    'docs/phase/phase-12-securite-fiabilite.md ; ces FAB manager ont été retirés en '
    'phase 37, le scénario reste utile comme test de non-régression général)',
    (tester) async {
      FlutterSecureStoragePlatform.instance = TestFlutterSecureStoragePlatform({});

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
          return http.Response(
            '[]',
            200,
            headers: {'content-type': 'application/json'},
          );
        }),
      );
      final repository = CubiqqRepository(client);
      final authProvider = AuthProvider(repository);
      await authProvider.connecter('resp@cubiqq.app', 'mot-de-passe');

      await tester.pumpWidget(
        MultiProvider(
          providers: [
            Provider.value(value: repository),
            ChangeNotifierProvider.value(value: authProvider),
            ChangeNotifierProvider(create: (_) => CamionsProvider(repository)),
            ChangeNotifierProvider(create: (_) => BlocsProvider(repository)),
            ChangeNotifierProvider(create: (_) => JourneesProvider(repository)),
            ChangeNotifierProvider(create: (_) => EmployesProvider(repository)),
            ChangeNotifierProvider(create: (_) => MissionsProvider(repository)),
            ChangeNotifierProvider(create: (_) => TrajetsProvider(repository)),
            ChangeNotifierProvider(create: (_) => ArretsProvider(repository)),
            ChangeNotifierProvider(create: (_) => TachesProvider(repository)),
          ],
          child: const MaterialApp(home: HomeShell()),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      // Bascule sur l'onglet Missions — Camions et Blocs restent montés en arrière-plan via
      // l'`IndexedStack` de `HomeShell`.
      await tester.tap(find.text('Missions'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));
      expect(tester.takeException(), isNull);

      await tester.tap(find.text('Tournée matin'));
      // Pas de `pumpAndSettle` ici : un spinner indéterminé qui ne se résorbe jamais le ferait
      // aussi expirer.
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
    },
  );
}
