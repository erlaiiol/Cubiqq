import 'dart:convert';

import 'package:cubiqq/api/local_demo_http_client.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;

/// Voir docs/phase/phase-23-demo-android-enrichie.md — le client de démo hors-ligne doit
/// désormais aussi servir le logo d'entreprise et générer les fiches PDF en direct (aucune des
/// deux routes n'existait avant cette phase, la démo répondait 404 pour les deux). Utilise le
/// vrai `donnees.json`/`entreprise_logo.png` embarqués (générés par
/// `scripts/exporter_demo_locale.py`), jamais de données réimplémentées à la main pour ce test
/// (même principe que le reste de la démo locale, voir phase 16).
Future<Map<String, dynamic>> _trajetParNom(
  LocalDemoHttpClient client,
  String motif,
) async {
  final reponse = await client.send(
    http.Request('GET', Uri.parse('http://local/trajets')),
  );
  final corps = jsonDecode(await reponse.stream.bytesToString()) as List;
  return corps.cast<Map<String, dynamic>>().firstWhere(
    (t) => (t['nom'] as String).contains(motif),
  );
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('GET /entreprise/logo sert le logo Cubiqq embarqué', () async {
    final client = await LocalDemoHttpClient.charger(
      demoEmail: 'demo@cubiqq.app',
      demoMotDePasse: 'demo12345',
    );

    final reponse = await client.send(
      http.Request('GET', Uri.parse('http://local/entreprise/logo')),
    );

    expect(reponse.statusCode, 200);
    expect(reponse.headers['content-type'], 'image/png');
    final octets = await reponse.stream.toBytes();
    expect(octets.length, greaterThan(1000));
    // Signature PNG (voir api/routers/entreprise.py, même vérification côté serveur réel).
    expect(octets.sublist(0, 4), [0x89, 0x50, 0x4E, 0x47]);
  });

  test('PUT /entreprise/logo est refusé en démo hors-ligne (409, pas un succès simulé)', () async {
    final client = await LocalDemoHttpClient.charger(
      demoEmail: 'demo@cubiqq.app',
      demoMotDePasse: 'demo12345',
    );

    final reponse = await client.send(
      http.Request('PUT', Uri.parse('http://local/entreprise/logo')),
    );

    expect(reponse.statusCode, 409);
  });

  test(
    'GET /trajets/{id}/fiche-trajet.pdf génère un vrai PDF pour la tournée "camion complet"',
    () async {
      final client = await LocalDemoHttpClient.charger(
        demoEmail: 'demo@cubiqq.app',
        demoMotDePasse: 'demo12345',
      );
      final trajet = await _trajetParNom(client, 'Nice');

      final reponse = await client.send(
        http.Request(
          'GET',
          Uri.parse('http://local/trajets/${trajet['id']}/fiche-trajet.pdf'),
        ),
      );

      expect(reponse.statusCode, 200);
      expect(reponse.headers['content-type'], 'application/pdf');
      final octets = await reponse.stream.toBytes();
      expect(String.fromCharCodes(octets.sublist(0, 5)), '%PDF-');
      expect(octets.length, greaterThan(500));
    },
  );

  test(
    'GET /arrets/{id}/fiche-client.pdf génère un vrai PDF pour un arrêt du trajet "camion '
    'complet"',
    () async {
      final client = await LocalDemoHttpClient.charger(
        demoEmail: 'demo@cubiqq.app',
        demoMotDePasse: 'demo12345',
      );
      final reponseArrets = await client.send(
        http.Request('GET', Uri.parse('http://local/arrets')),
      );
      final arrets =
          jsonDecode(await reponseArrets.stream.bytesToString()) as List;
      final arret = arrets.cast<Map<String, dynamic>>().firstWhere(
        (a) => (a['libelle'] as String).contains('Nice Port'),
      );

      final reponse = await client.send(
        http.Request(
          'GET',
          Uri.parse('http://local/arrets/${arret['id']}/fiche-client.pdf'),
        ),
      );

      expect(reponse.statusCode, 200);
      final octets = await reponse.stream.toBytes();
      expect(String.fromCharCodes(octets.sublist(0, 5)), '%PDF-');
    },
  );

  test('une route inconnue continue de répondre 404', () async {
    final client = await LocalDemoHttpClient.charger(
      demoEmail: 'demo@cubiqq.app',
      demoMotDePasse: 'demo12345',
    );

    final reponse = await client.send(
      http.Request('GET', Uri.parse('http://local/trajets/inconnu/fiche-inconnue.pdf')),
    );

    expect(reponse.statusCode, 404);
  });
}
