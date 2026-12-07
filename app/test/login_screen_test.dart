import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/screens/login_screen.dart';
import 'package:cubiqq/state/auth_provider.dart';
import 'package:cubiqq/state/blocs_provider.dart';
import 'package:cubiqq/state/camions_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

Widget _envelopper(Widget enfant) {
  final client = ApiClient(
    baseUrl: 'http://test.local',
    httpClient: MockClient((_) async => http.Response('{}', 200)),
  );
  final repository = CubiqqRepository(client);
  return MultiProvider(
    providers: [
      Provider.value(value: repository),
      ChangeNotifierProvider(create: (_) => AuthProvider(repository)),
      ChangeNotifierProvider(create: (_) => CamionsProvider(repository)),
      ChangeNotifierProvider(create: (_) => BlocsProvider(repository)),
    ],
    child: MaterialApp(home: enfant),
  );
}

void main() {
  testWidgets("l'email et le mot de passe sont validés avant soumission", (
    tester,
  ) async {
    await tester.pumpWidget(_envelopper(const LoginScreen()));

    await tester.tap(find.text('Se connecter'));
    await tester.pump();

    expect(find.text('Email invalide'), findsOneWidget);
    expect(find.text('Au moins 8 caractères'), findsOneWidget);
  });

  testWidgets(
    "pas d'inscription libre-service (voir docs/phase/phase-12-securite-fiabilite.md)",
    (tester) async {
      await tester.pumpWidget(_envelopper(const LoginScreen()));

      expect(find.text('Se connecter'), findsOneWidget);
      expect(find.text("S'inscrire"), findsNothing);
      expect(find.text("Pas de compte ? S'inscrire"), findsNothing);
    },
  );

  testWidgets(
    "l'option de connexion via QR est proposée (voir "
    'docs/phase/phase-27-partage-lien-multi-tenant.md)',
    (tester) async {
      await tester.pumpWidget(_envelopper(const LoginScreen()));

      expect(find.text('Se connecter via QR'), findsOneWidget);
      expect(find.byIcon(Icons.qr_code_scanner), findsOneWidget);
    },
  );
}
