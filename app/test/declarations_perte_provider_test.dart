import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/models/declaration_perte.dart';
import 'package:cubiqq/state/declarations_perte_provider.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const _jsonHeaders = {'content-type': 'application/json'};
const _tacheId = 'tache-1';
const _produitId = 'produit-1';

DeclarationPerte _declarationAEnvoyer() => const DeclarationPerte(
  tacheId: _tacheId,
  lignes: [LigneDeclarationPerte(produitId: _produitId, quantitePerdue: 2)],
);

void main() {
  group('DeclarationsPerteProvider.creer', () {
    test(
      "renvoie null et envoie le bon corps quand l'API répond 201 (voir "
      'docs/phase/phase-40-declaration-perte-produit.md)',
      () async {
        Map<String, dynamic>? corpsEnvoye;
        final client = ApiClient(
          baseUrl: 'http://test.local',
          httpClient: MockClient((request) async {
            expect(request.method, 'POST');
            expect(request.url.path, '/declarations-perte');
            corpsEnvoye = jsonDecode(request.body) as Map<String, dynamic>;
            return http.Response(
              jsonEncode({
                'id': 'declaration-1',
                'entreprise_id': 'entreprise-1',
                'tache_id': _tacheId,
                'lignes': [
                  {
                    'produit_id': _produitId,
                    'quantite_perdue': 2,
                    'prix_achat_unitaire_eur_au_moment': null,
                  },
                ],
                'statut': 'declaree',
                'declare_par_id': 'utilisateur-1',
                'declare_le': '2026-09-20T10:00:00Z',
                'valide_par_id': null,
                'valide_le': null,
                'commentaire_rejet': null,
                'cout_total_eur': null,
              }),
              201,
              headers: _jsonHeaders,
            );
          }),
        );
        final provider = DeclarationsPerteProvider(CubiqqRepository(client));

        final erreur = await provider.creer(_declarationAEnvoyer());

        expect(erreur, isNull);
        expect(corpsEnvoye, {
          'tache_id': _tacheId,
          'lignes': [
            {'produit_id': _produitId, 'quantite_perdue': 2},
          ],
        });
      },
    );

    test(
      "renvoie le message d'erreur de l'API sans le modifier (ex : produit hors composition "
      'de la tâche, 422)',
      () async {
        final client = ApiClient(
          baseUrl: 'http://test.local',
          httpClient: MockClient((request) async {
            return http.Response(
              jsonEncode({
                'detail': "Le produit $_produitId n'appartient à aucun bloc de cette tâche.",
              }),
              422,
              headers: _jsonHeaders,
            );
          }),
        );
        final provider = DeclarationsPerteProvider(CubiqqRepository(client));

        final erreur = await provider.creer(_declarationAEnvoyer());

        expect(
          erreur,
          "Le produit $_produitId n'appartient à aucun bloc de cette tâche.",
        );
      },
    );

    test('renvoie un message générique quand le serveur est injoignable', () async {
      final client = ApiClient(
        baseUrl: 'http://test.local',
        httpClient: MockClient((request) async {
          throw http.ClientException('connexion refusée');
        }),
      );
      final provider = DeclarationsPerteProvider(CubiqqRepository(client));

      final erreur = await provider.creer(_declarationAEnvoyer());

      expect(erreur, isNotNull);
    });
  });
}
