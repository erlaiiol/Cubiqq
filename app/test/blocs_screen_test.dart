import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/screens/blocs_screen.dart';
import 'package:cubiqq/state/auth_provider.dart';
import 'package:cubiqq/state/blocs_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

const _jsonHeaders = {'content-type': 'application/json'};

Map<String, dynamic> _blocJson({
  required String id,
  required String statut,
  String? supprimeLe,
}) => {
  'id': id,
  'identifiant': 'BLOC-$id',
  'type_mobilite': 'palette',
  'longueur_cm': 100.0,
  'largeur_cm': 100.0,
  'hauteur_cm': 100.0,
  'poids_kg': 50.0,
  'destination': 'Lyon',
  'orientation_autorisee': true,
  'empilable': false,
  'fixation_contenu': 'sangle',
  'statut': statut,
  'supprime_le': supprimeLe,
};

void main() {
  testWidgets('le badge de statut du bloc est affiché', (tester) async {
    final client = ApiClient(
      baseUrl: 'http://test.local',
      httpClient: MockClient((request) async {
        if (request.url.path == '/blocs') {
          return http.Response(
            jsonEncode([
              _blocJson(id: '1', statut: 'en_mission'),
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
          ChangeNotifierProvider(create: (_) => AuthProvider(repository)),
          ChangeNotifierProvider(create: (_) => BlocsProvider(repository)),
        ],
        child: const MaterialApp(home: BlocsScreen()),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    expect(find.text('En mission'), findsOneWidget);

    // Consultation seule depuis la phase 37 (recentrage worker) — aucune action de gestion
    // (créer/modifier/supprimer/corbeille) n'est exposée par cet écran.
    expect(find.byType(FloatingActionButton), findsNothing);
    expect(find.byIcon(Icons.edit_outlined), findsNothing);
    expect(find.byIcon(Icons.delete_outline), findsNothing);
  });
}
