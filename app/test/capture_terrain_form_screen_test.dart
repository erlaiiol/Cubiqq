import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/models/tache.dart';
import 'package:cubiqq/screens/capture_terrain_form_screen.dart';
import 'package:cubiqq/state/capture_terrain_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

const _jsonHeaders = {'content-type': 'application/json'};
const _tacheId = 'tache-1';
const _clientId = 'client-1';
const _lieuId = 'lieu-1';

const _tache = Tache(
  id: _tacheId,
  trajetId: 'trajet-1',
  typeTache: TypeTache.depot,
  rang: 0,
  camionId: 'camion-1',
  arretId: 'arret-1',
);

Widget _envelopper({
  String? clientId,
  String? lieuId,
  void Function(String path, Map<String, dynamic> corps)? onRequete,
}) {
  final client = ApiClient(
    baseUrl: 'http://test.local',
    httpClient: MockClient((request) async {
      onRequete?.call(
        request.url.path,
        jsonDecode(request.body) as Map<String, dynamic>,
      );
      // `categorie` doit rester une valeur valide de l'enum de la cible appelée — l'incident
      // n'a pas de valeur "qualite" (voir `api.models.CategorieIncidentOperationnel`).
      final categorie = request.url.path == '/incidents' ? 'retard' : 'qualite';
      return http.Response(
        jsonEncode({
          'id': 'capture-1',
          'client_id': _clientId,
          'lieu_id': _lieuId,
          'categorie': categorie,
          'score': null,
          'constate_le': '2026-09-20',
          'texte': 'Constat',
          'mission_id': null,
          'trajet_id': null,
          'tache_id': _tacheId,
          'camion_id': null,
          'bloc_id': null,
          'employe_id': null,
          'statut': 'declaree',
          'supprime_le': null,
          'cree_par_id': 'utilisateur-1',
          'cree_le': '2026-09-20T10:00:00Z',
          'valide_par_id': null,
          'valide_le': null,
          'commentaire_rejet': null,
        }),
        201,
        headers: _jsonHeaders,
      );
    }),
  );
  final repository = CubiqqRepository(client);

  return MultiProvider(
    providers: [
      Provider.value(value: repository),
      ChangeNotifierProvider(create: (_) => CaptureTerrainProvider(repository)),
    ],
    child: MaterialApp(
      home: CaptureTerrainFormScreen(
        tache: _tache,
        clientId: clientId,
        lieuId: lieuId,
        libelleContexte: 'Trajet A · Client Lyon',
      ),
    ),
  );
}

void main() {
  testWidgets(
    'le sélecteur de type ne propose que les cibles disponibles (voir '
    'docs/phase/phase-41-capture-terrain-validation-qr.md) : incident seul quand ni client ni '
    'lieu ne sont connus',
    (tester) async {
      await tester.pumpWidget(_envelopper());
      await tester.pump();

      // Aucune observation possible sans client_id/lieu_id connus — un seul type disponible
      // (incident), donc pas de sélecteur affiché du tout (voir
      // `_typesDisponibles.length > 1` dans l'écran).
      expect(find.text('Incident'), findsNothing);
      expect(find.byKey(const Key('categorie_incident')), findsOneWidget);
    },
  );

  testWidgets(
    'le sélecteur propose Client/Lieu/Incident quand les trois cibles sont disponibles',
    (tester) async {
      await tester.pumpWidget(
        _envelopper(clientId: _clientId, lieuId: _lieuId),
      );
      await tester.pump();

      expect(find.text('Client'), findsOneWidget);
      expect(find.text('Lieu'), findsOneWidget);
      expect(find.text('Incident'), findsOneWidget);
      // Le premier type disponible (Client) est sélectionné par défaut.
      expect(find.byKey(const Key('categorie_observation_client')), findsOneWidget);
    },
  );

  testWidgets(
    'le contexte transmis est affiché en tête de formulaire',
    (tester) async {
      await tester.pumpWidget(_envelopper());
      await tester.pump();

      expect(find.text('Trajet A · Client Lyon'), findsOneWidget);
    },
  );

  testWidgets(
    'le bouton de soumission reste désactivé tant que la description est vide, puis '
    'envoie un incident rattaché à la tâche',
    (tester) async {
      String? cheminAppele;
      Map<String, dynamic>? corpsEnvoye;
      await tester.pumpWidget(
        _envelopper(
          onRequete: (chemin, corps) {
            cheminAppele = chemin;
            corpsEnvoye = corps;
          },
        ),
      );
      await tester.pump();

      final boutonAvant = tester.widget<ElevatedButton>(
        find.widgetWithText(ElevatedButton, 'Envoyer le signalement'),
      );
      expect(boutonAvant.onPressed, isNull);

      await tester.enterText(
        find.byKey(const Key('texte_capture_terrain')),
        'Retard important à cause du trafic',
      );
      await tester.pump();

      final boutonApres = tester.widget<ElevatedButton>(
        find.widgetWithText(ElevatedButton, 'Envoyer le signalement'),
      );
      expect(boutonApres.onPressed, isNotNull);

      await tester.tap(find.widgetWithText(ElevatedButton, 'Envoyer le signalement'));
      await tester.pumpAndSettle();

      expect(cheminAppele, '/incidents');
      expect(corpsEnvoye?['categorie'], 'retard');
      expect(corpsEnvoye?['tache_id'], _tacheId);
      expect(corpsEnvoye?['texte'], 'Retard important à cause du trafic');
    },
  );
}
