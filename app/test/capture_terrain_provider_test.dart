import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/models/incident_operationnel.dart';
import 'package:cubiqq/models/observation_client.dart';
import 'package:cubiqq/models/observation_lieu.dart';
import 'package:cubiqq/state/capture_terrain_provider.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const _jsonHeaders = {'content-type': 'application/json'};
const _tacheId = 'tache-1';
const _clientId = 'client-1';
const _lieuId = 'lieu-1';

CaptureTerrainProvider _fournirProvider(MockClientHandler gestionnaire) {
  final client = ApiClient(
    baseUrl: 'http://test.local',
    httpClient: MockClient(gestionnaire),
  );
  return CaptureTerrainProvider(CubiqqRepository(client));
}

void main() {
  group(
    'CaptureTerrainProvider.creerObservationClient (voir '
    'docs/phase/phase-41-capture-terrain-validation-qr.md)',
    () {
      test('renvoie null et envoie le bon corps quand l\'API répond 201', () async {
        Map<String, dynamic>? corpsEnvoye;
        final provider = _fournirProvider((request) async {
          expect(request.method, 'POST');
          expect(request.url.path, '/clients/$_clientId/observations');
          corpsEnvoye = jsonDecode(request.body) as Map<String, dynamic>;
          return http.Response(
            jsonEncode({
              'id': 'observation-1',
              'client_id': _clientId,
              'categorie': 'qualite',
              'score': null,
              'constate_le': '2026-09-20',
              'texte': 'Client satisfait',
              'mission_id': null,
              'tache_id': _tacheId,
              'employe_id': null,
              'statut': 'declaree',
              'cree_par_id': 'utilisateur-1',
              'cree_le': '2026-09-20T10:00:00Z',
              'valide_par_id': null,
              'valide_le': null,
              'commentaire_rejet': null,
            }),
            201,
            headers: _jsonHeaders,
          );
        });

        final erreur = await provider.creerObservationClient(
          _clientId,
          ObservationClient(
            categorie: CategorieObservationClient.qualite,
            constateLe: DateTime(2026, 9, 20),
            texte: 'Client satisfait',
            tacheId: _tacheId,
          ),
        );

        expect(erreur, isNull);
        expect(corpsEnvoye, {
          'categorie': 'qualite',
          'constate_le': '2026-09-20',
          'texte': 'Client satisfait',
          'tache_id': _tacheId,
        });
      });

      test("renvoie le message d'erreur de l'API sans le modifier", () async {
        final provider = _fournirProvider((request) async {
          return http.Response(
            jsonEncode({'detail': 'Tâche introuvable.'}),
            404,
            headers: _jsonHeaders,
          );
        });

        final erreur = await provider.creerObservationClient(
          _clientId,
          ObservationClient(
            categorie: CategorieObservationClient.qualite,
            constateLe: DateTime(2026, 9, 20),
            texte: 'Client satisfait',
            tacheId: _tacheId,
          ),
        );

        expect(erreur, 'Tâche introuvable.');
      });

      test('renvoie un message générique quand le serveur est injoignable', () async {
        final provider = _fournirProvider((request) async {
          throw http.ClientException('connexion refusée');
        });

        final erreur = await provider.creerObservationClient(
          _clientId,
          ObservationClient(
            categorie: CategorieObservationClient.qualite,
            constateLe: DateTime(2026, 9, 20),
            texte: 'Client satisfait',
            tacheId: _tacheId,
          ),
        );

        expect(erreur, isNotNull);
      });
    },
  );

  group('CaptureTerrainProvider.creerObservationLieu', () {
    test('renvoie null et envoie le bon corps quand l\'API répond 201', () async {
      Map<String, dynamic>? corpsEnvoye;
      final provider = _fournirProvider((request) async {
        expect(request.method, 'POST');
        expect(request.url.path, '/lieux/$_lieuId/observations');
        corpsEnvoye = jsonDecode(request.body) as Map<String, dynamic>;
        return http.Response(
          jsonEncode({
            'id': 'observation-2',
            'lieu_id': _lieuId,
            'categorie': 'defaut',
            'constate_le': '2026-09-20',
            'texte': 'Quai encombré',
            'mission_id': null,
            'tache_id': _tacheId,
            'statut': 'declaree',
            'cree_par_id': 'utilisateur-1',
            'cree_le': '2026-09-20T10:00:00Z',
            'valide_par_id': null,
            'valide_le': null,
            'commentaire_rejet': null,
          }),
          201,
          headers: _jsonHeaders,
        );
      });

      final erreur = await provider.creerObservationLieu(
        _lieuId,
        ObservationLieu(
          categorie: CategorieObservationLieu.defaut,
          constateLe: DateTime(2026, 9, 20),
          texte: 'Quai encombré',
          tacheId: _tacheId,
        ),
      );

      expect(erreur, isNull);
      expect(corpsEnvoye, {
        'categorie': 'defaut',
        'constate_le': '2026-09-20',
        'texte': 'Quai encombré',
        'tache_id': _tacheId,
      });
    });

    test("renvoie le message d'erreur de l'API sans le modifier", () async {
      final provider = _fournirProvider((request) async {
        return http.Response(
          jsonEncode({'detail': 'Lieu introuvable.'}),
          404,
          headers: _jsonHeaders,
        );
      });

      final erreur = await provider.creerObservationLieu(
        _lieuId,
        ObservationLieu(
          categorie: CategorieObservationLieu.defaut,
          constateLe: DateTime(2026, 9, 20),
          texte: 'Quai encombré',
          tacheId: _tacheId,
        ),
      );

      expect(erreur, 'Lieu introuvable.');
    });

    test('renvoie un message générique quand le serveur est injoignable', () async {
      final provider = _fournirProvider((request) async {
        throw http.ClientException('connexion refusée');
      });

      final erreur = await provider.creerObservationLieu(
        _lieuId,
        ObservationLieu(
          categorie: CategorieObservationLieu.defaut,
          constateLe: DateTime(2026, 9, 20),
          texte: 'Quai encombré',
          tacheId: _tacheId,
        ),
      );

      expect(erreur, isNotNull);
    });
  });

  group('CaptureTerrainProvider.creerIncident', () {
    test('renvoie null et envoie le bon corps quand l\'API répond 201', () async {
      Map<String, dynamic>? corpsEnvoye;
      final provider = _fournirProvider((request) async {
        expect(request.method, 'POST');
        expect(request.url.path, '/incidents');
        corpsEnvoye = jsonDecode(request.body) as Map<String, dynamic>;
        return http.Response(
          jsonEncode({
            'id': 'incident-1',
            'categorie': 'retard',
            'constate_le': '2026-09-20T10:00:00',
            'texte': 'Retard de 30 minutes',
            'cout_estime_eur': 50.0,
            'mission_id': null,
            'trajet_id': null,
            'tache_id': _tacheId,
            'camion_id': null,
            'bloc_id': null,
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
      });

      final erreur = await provider.creerIncident(
        IncidentOperationnel(
          categorie: CategorieIncidentOperationnel.retard,
          constateLe: DateTime(2026, 9, 20, 10),
          texte: 'Retard de 30 minutes',
          coutEstimeEur: 50.0,
          tacheId: _tacheId,
        ),
      );

      expect(erreur, isNull);
      expect(corpsEnvoye?['categorie'], 'retard');
      expect(corpsEnvoye?['texte'], 'Retard de 30 minutes');
      expect(corpsEnvoye?['cout_estime_eur'], 50.0);
      expect(corpsEnvoye?['tache_id'], _tacheId);
      expect(corpsEnvoye?.containsKey('mission_id'), isFalse);
    });

    test("renvoie le message d'erreur de l'API sans le modifier (ex : rattachement "
        'ambigu, 422)', () async {
      final provider = _fournirProvider((request) async {
        return http.Response(
          jsonEncode({
            'detail': 'Un incident doit être rattaché à exactement une entité.',
          }),
          422,
          headers: _jsonHeaders,
        );
      });

      final erreur = await provider.creerIncident(
        IncidentOperationnel(
          categorie: CategorieIncidentOperationnel.retard,
          constateLe: DateTime(2026, 9, 20, 10),
          texte: 'Retard de 30 minutes',
          tacheId: _tacheId,
        ),
      );

      expect(erreur, 'Un incident doit être rattaché à exactement une entité.');
    });

    test('renvoie un message générique quand le serveur est injoignable', () async {
      final provider = _fournirProvider((request) async {
        throw http.ClientException('connexion refusée');
      });

      final erreur = await provider.creerIncident(
        IncidentOperationnel(
          categorie: CategorieIncidentOperationnel.retard,
          constateLe: DateTime(2026, 9, 20, 10),
          texte: 'Retard de 30 minutes',
          tacheId: _tacheId,
        ),
      );

      expect(erreur, isNotNull);
    });
  });
}
