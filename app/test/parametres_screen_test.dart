import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/screens/parametres_screen.dart';
import 'package:cubiqq/state/auth_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/test/test_flutter_secure_storage_platform.dart';
import 'package:flutter_secure_storage_platform_interface/flutter_secure_storage_platform_interface.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

const _jsonHeaders = {'content-type': 'application/json'};

CubiqqRepository _repository() {
  final client = ApiClient(
    baseUrl: 'http://test.local',
    httpClient: MockClient((request) async {
      if (request.method == 'POST' && request.url.path == '/auth/connexion') {
        return http.Response(
          jsonEncode({'access_token': 'jeton-test', 'token_type': 'bearer'}),
          200,
          headers: _jsonHeaders,
        );
      }
      if (request.url.path == '/auth/moi') {
        return http.Response(
          jsonEncode({
            'id': 'user-1',
            'email': 'resp@cubiqq.app',
            'role': 'responsable_logistique',
            'marge_cm': null,
            'marge_volume_ratio': null,
          }),
          200,
          headers: _jsonHeaders,
        );
      }
      return http.Response('{}', 200, headers: _jsonHeaders);
    }),
  );
  return CubiqqRepository(client);
}

void main() {
  testWidgets(
    'la marge de sécurité personnelle et les infos de compte s\'affichent, sans les sections '
    'manager (logo/statistiques/comptes équipe — retirées en phase 37, couvertes par le web)',
    (tester) async {
      FlutterSecureStoragePlatform.instance = TestFlutterSecureStoragePlatform({});
      final repository = _repository();
      final authProvider = AuthProvider(repository);
      await authProvider.connecter('resp@cubiqq.app', 'mot-de-passe');

      await tester.pumpWidget(
        MultiProvider(
          providers: [
            Provider.value(value: repository),
            ChangeNotifierProvider.value(value: authProvider),
          ],
          child: const MaterialApp(home: ParametresScreen()),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.text('MARGE DE SÉCURITÉ'), findsOneWidget);
      expect(find.text('resp@cubiqq.app'), findsOneWidget);
      expect(find.text("LOGO DE L'ENTREPRISE"), findsNothing);
      expect(find.text('STATISTIQUES'), findsNothing);
      expect(find.text("COMPTES DE L'ÉQUIPE"), findsNothing);
    },
  );
}
