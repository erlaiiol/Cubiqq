import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/models/tache.dart';
import 'package:cubiqq/screens/declaration_perte_form_screen.dart';
import 'package:cubiqq/state/blocs_provider.dart';
import 'package:cubiqq/state/declarations_perte_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

const _jsonHeaders = {'content-type': 'application/json'};
const _tacheId = 'tache-1';
const _bloc1Id = 'bloc-1';
const _bloc2Id = 'bloc-2';
const _produitDansBloc1 = 'produit-carton';
const _produitDansBloc2 = 'produit-verre';
const _produitHorsTache = 'produit-jamais-charge';

Map<String, dynamic> _blocJson({
  required String id,
  required List<Map<String, dynamic>> composition,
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
  'statut': 'en_mission',
  'supprime_le': null,
  'composition': composition,
};

Map<String, dynamic> _produitJson(String id, String nom) => {
  'id': id,
  'nom': nom,
  'poids_unitaire_kg': 1.0,
  'longueur_cm': 10.0,
  'largeur_cm': 10.0,
  'hauteur_cm': 10.0,
  'stock_total': 50,
  'prix_achat_unitaire_eur': 5.0,
  'prix_vente_unitaire_eur': 9.0,
  'supprime_le': null,
};

Widget _envelopper() {
  const tache = Tache(
    id: _tacheId,
    trajetId: 'trajet-1',
    typeTache: TypeTache.depot,
    rang: 0,
    camionId: 'camion-1',
    arretId: 'arret-1',
    blocIds: [_bloc1Id, _bloc2Id],
  );

  final client = ApiClient(
    baseUrl: 'http://test.local',
    httpClient: MockClient((request) async {
      if (request.url.path == '/blocs') {
        return http.Response(
          jsonEncode([
            _blocJson(
              id: _bloc1Id,
              composition: [
                {'produit_id': _produitDansBloc1, 'quantite': 4},
              ],
            ),
            _blocJson(
              id: _bloc2Id,
              composition: [
                {'produit_id': _produitDansBloc2, 'quantite': 2},
              ],
            ),
          ]),
          200,
          headers: _jsonHeaders,
        );
      }
      if (request.url.path == '/produits') {
        return http.Response(
          jsonEncode([
            _produitJson(_produitDansBloc1, 'Cartons standards'),
            _produitJson(_produitDansBloc2, 'Verres à pied'),
            // Présent au catalogue mais jamais chargé dans un bloc de CETTE tâche — ne doit
            // jamais apparaître dans le formulaire (voir
            // api/routers/declarations_perte.py::_verifier_produits_de_la_tache_ou_422).
            _produitJson(_produitHorsTache, 'Produit non lié à la tâche'),
          ]),
          200,
          headers: _jsonHeaders,
        );
      }
      return http.Response('{}', 200, headers: _jsonHeaders);
    }),
  );
  final repository = CubiqqRepository(client);

  return MultiProvider(
    providers: [
      Provider.value(value: repository),
      ChangeNotifierProvider(create: (_) => BlocsProvider(repository)..charger()),
      ChangeNotifierProvider(create: (_) => DeclarationsPerteProvider(repository)),
    ],
    child: const MaterialApp(
      home: DeclarationPerteFormScreen(
        tache: tache,
        libelleContexte: 'Trajet A · Client Lyon',
      ),
    ),
  );
}

void main() {
  testWidgets(
    'seuls les produits présents dans la composition des blocs de la tâche sont proposés '
    '(voir docs/phase/phase-40-declaration-perte-produit.md)',
    (tester) async {
      await tester.pumpWidget(_envelopper());
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.text('Cartons standards'), findsOneWidget);
      expect(find.text('Verres à pied'), findsOneWidget);
      expect(find.text('Produit non lié à la tâche'), findsNothing);

      // Le bouton de soumission reste désactivé tant qu'aucune quantité n'a été saisie (voir
      // validation côté écran : au moins une ligne > 0).
      final bouton = tester.widget<ElevatedButton>(
        find.widgetWithText(ElevatedButton, 'Déclarer la perte'),
      );
      expect(bouton.onPressed, isNull);

      await tester.enterText(find.byKey(Key('quantite_$_produitDansBloc1')), '2');
      await tester.pump();

      final boutonApres = tester.widget<ElevatedButton>(
        find.widgetWithText(ElevatedButton, 'Déclarer la perte'),
      );
      expect(boutonApres.onPressed, isNotNull);
    },
  );

  testWidgets(
    'le contexte (trajet · arrêt) transmis est affiché en tête de formulaire',
    (tester) async {
      await tester.pumpWidget(_envelopper());
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.text('Trajet A · Client Lyon'), findsOneWidget);
    },
  );
}
