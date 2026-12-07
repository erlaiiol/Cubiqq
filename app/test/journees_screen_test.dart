import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/screens/journees_screen.dart';
import 'package:cubiqq/state/journees_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:provider/provider.dart';

const _journeeId = '11111111-1111-1111-1111-111111111111';
const _jsonHeaders = {'content-type': 'application/json'};

void main() {
  setUpAll(() async {
    await initializeDateFormatting('fr_FR');
  });

  testWidgets(
    'la liste des journées s\'affiche en lecture seule (gestion retirée en phase 37, voir '
    'docs/phase/phase-37-recentrage-app-mobile-worker.md)',
    (tester) async {
      final client = ApiClient(
        baseUrl: 'http://test.local',
        httpClient: MockClient((request) async {
          if (request.url.path == '/journees') {
            return http.Response(
              jsonEncode([
                {
                  'id': _journeeId,
                  'date': '2026-09-01',
                  'supprime_le': null,
                  'cree_le': '2026-08-01T00:00:00Z',
                  'modifie_le': '2026-08-01T00:00:00Z',
                },
              ]),
              200,
              headers: _jsonHeaders,
            );
          }
          return http.Response('{}', 200, headers: _jsonHeaders);
        }),
      );
      final repository = CubiqqRepository(client);

      await tester.pumpWidget(
        MultiProvider(
          providers: [
            Provider.value(value: repository),
            ChangeNotifierProvider(create: (_) => JourneesProvider(repository)),
          ],
          child: const MaterialApp(home: JourneesScreen()),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.textContaining('septembre'), findsOneWidget);
      expect(find.byType(FloatingActionButton), findsNothing);
      expect(find.text('Voir la corbeille'), findsNothing);
      expect(find.byIcon(Icons.edit_outlined), findsNothing);
      expect(find.byIcon(Icons.delete_outline), findsNothing);
    },
  );
}
