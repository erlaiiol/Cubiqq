import 'dart:convert';

import 'package:cubiqq/api/api_client.dart';
import 'package:cubiqq/api/cubiqq_repository.dart';
import 'package:cubiqq/screens/trajet_detail_screen.dart';
import 'package:cubiqq/state/arrets_provider.dart';
import 'package:cubiqq/state/auth_provider.dart';
import 'package:cubiqq/state/blocs_provider.dart';
import 'package:cubiqq/state/camions_provider.dart';
import 'package:cubiqq/state/capture_terrain_provider.dart';
import 'package:cubiqq/state/declarations_perte_provider.dart';
import 'package:cubiqq/state/lieux_provider.dart';
import 'package:cubiqq/state/missions_provider.dart';
import 'package:cubiqq/state/taches_provider.dart';
import 'package:cubiqq/state/trajets_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/test/test_flutter_secure_storage_platform.dart';
import 'package:flutter_secure_storage_platform_interface/flutter_secure_storage_platform_interface.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';

const _trajetId = 'trajet-1';
const _arretId = 'arret-1';
const _tacheDepotId = 'tache-depot-1';
const _tacheChargementId = 'tache-chargement-1';
const _jsonHeaders = {'content-type': 'application/json'};

/// Le rendu réel du dialogue d'impression natif (`Printing.layoutPdf`) n'est pas simulable en
/// `flutter test` (canal de plateforme, voir docs/phase/phase-19-fiches-pdf-logistiques.md) —
/// ces tests font donc échouer volontairement la récupération des bytes (404) pour vérifier que
/// l'écran déclenche bien la bonne requête et affiche l'erreur, sans jamais atteindre l'appel à
/// `Printing`. `onFicheTrajet`/`onFicheClient` notent que la requête a bien été émise.
/// `role`, quand fourni, connecte l'utilisateur (via `/auth/connexion` + `/auth/moi` mockés)
/// avant le premier `pump` — nécessaire pour tester le rôle-gating de l'action « Signaler une
/// perte » (voir docs/phase/phase-40-declaration-perte-produit.md). Piège connu : toute
/// connexion passe par le stockage sécurisé, qu'il faut mocker AVANT d'appeler `connecter()`
/// (voir docs/phase/phase-19-fiches-pdf-logistiques.md).
///
/// `avecTaches`, quand `true`, expose une tâche DÉPÔT (rattachée à `_arretId`) et une tâche
/// CHARGEMENT (sans arrêt) — pour vérifier que l'action n'apparaît que sur la première.
Future<Widget> _envelopper({
  VoidCallback? onFicheTrajet,
  VoidCallback? onFicheClient,
  bool arretRattacheAUnLieu = false,
  bool avecTaches = false,
  String? role,
  // Voir docs/phase/phase-41-capture-terrain-validation-qr.md — le QR de fin de tournée n'est
  // affiché que lorsque la Mission parente (id `mission-1`, voir le fixture `/trajets`
  // ci-dessous) est `terminee`.
  String missionStatut = 'planifiee',
}) async {
  const lieuId = 'lieu-1';
  final client = ApiClient(
    baseUrl: 'http://test.local',
    httpClient: MockClient((request) async {
      if (request.url.path == '/trajets/$_trajetId/fiche-trajet.pdf') {
        onFicheTrajet?.call();
        return http.Response('{"detail":"Introuvable."}', 404, headers: _jsonHeaders);
      }
      if (request.url.path == '/arrets/$_arretId/fiche-client.pdf') {
        onFicheClient?.call();
        return http.Response('{"detail":"Introuvable."}', 404, headers: _jsonHeaders);
      }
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
            'id': 'utilisateur-1',
            'email': 'test@cubiqq.app',
            'role': role ?? 'employe',
            'marge_cm': null,
            'marge_volume_ratio': null,
          }),
          200,
          headers: _jsonHeaders,
        );
      }
      if (request.url.path == '/trajets') {
        return http.Response(
          jsonEncode([
            {
              'id': _trajetId,
              'mission_id': 'mission-1',
              'nom': 'Trajet A',
              'supprime_le': null,
            },
          ]),
          200,
          headers: _jsonHeaders,
        );
      }
      if (request.url.path == '/arrets') {
        return http.Response(
          jsonEncode([
            {
              'id': _arretId,
              'trajet_id': _trajetId,
              'libelle': 'Client Lyon',
              'rang': 0,
              'lieu_id': arretRattacheAUnLieu ? lieuId : null,
              'supprime_le': null,
            },
          ]),
          200,
          headers: _jsonHeaders,
        );
      }
      if (request.url.path == '/lieux') {
        return http.Response(
          jsonEncode(
            arretRattacheAUnLieu
                ? [
                    {
                      'id': lieuId,
                      'nom': 'Entrepôt Nord',
                      'hauteur_quai_cm': 120.0,
                      'tonnage_max_kg': 19000.0,
                      'supprime_le': null,
                    },
                  ]
                : [],
          ),
          200,
          headers: _jsonHeaders,
        );
      }
      if (request.url.path == '/taches') {
        return http.Response(
          jsonEncode(
            avecTaches
                ? [
                    {
                      'id': _tacheDepotId,
                      'trajet_id': _trajetId,
                      'type_tache': 'depot',
                      'rang': 0,
                      'camion_id': 'camion-1',
                      'arret_id': _arretId,
                      'bloc_ids': <String>[],
                      'supprime_le': null,
                    },
                    {
                      'id': _tacheChargementId,
                      'trajet_id': _trajetId,
                      'type_tache': 'chargement',
                      'rang': 1,
                      'camion_id': 'camion-1',
                      'arret_id': null,
                      'bloc_ids': <String>[],
                      'supprime_le': null,
                    },
                  ]
                : [],
          ),
          200,
          headers: _jsonHeaders,
        );
      }
      if (request.url.path == '/missions') {
        return http.Response(
          jsonEncode([
            {
              'id': 'mission-1',
              'nom': 'Mission A',
              'journee_id': 'journee-1',
              'employe_ids': <String>['employe-1'],
              'statut': missionStatut,
              'supprime_le': null,
            },
          ]),
          200,
          headers: _jsonHeaders,
        );
      }
      if (request.url.path == '/camions' ||
          request.url.path == '/blocs' ||
          request.url.path == '/produits') {
        return http.Response('[]', 200, headers: _jsonHeaders);
      }
      return http.Response('{}', 200, headers: _jsonHeaders);
    }),
  );
  final repository = CubiqqRepository(client);
  final authProvider = AuthProvider(repository);
  if (role != null) {
    FlutterSecureStoragePlatform.instance = TestFlutterSecureStoragePlatform({});
    await authProvider.connecter('test@cubiqq.app', 'mot-de-passe');
  }
  return MultiProvider(
    providers: [
      Provider.value(value: repository),
      ChangeNotifierProvider.value(value: authProvider),
      ChangeNotifierProvider(create: (_) => TrajetsProvider(repository)..charger()),
      ChangeNotifierProvider(create: (_) => ArretsProvider(repository)..charger()),
      ChangeNotifierProvider(create: (_) => TachesProvider(repository)..charger()),
      ChangeNotifierProvider(create: (_) => CamionsProvider(repository)..charger()),
      ChangeNotifierProvider(create: (_) => LieuxProvider(repository)..charger()),
      ChangeNotifierProvider(create: (_) => BlocsProvider(repository)..charger()),
      ChangeNotifierProvider(create: (_) => MissionsProvider(repository)..charger()),
      ChangeNotifierProvider(create: (_) => DeclarationsPerteProvider(repository)),
      ChangeNotifierProvider(create: (_) => CaptureTerrainProvider(repository)),
    ],
    child: const MaterialApp(home: TrajetDetailScreen(trajetId: _trajetId)),
  );
}

void main() {
  testWidgets(
    "l'action « Fiche trajet » de la barre de titre déclenche la récupération du PDF du trajet",
    (tester) async {
      var appelee = false;
      await tester.pumpWidget(await _envelopper(onFicheTrajet: () => appelee = true));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      await tester.tap(find.byTooltip('Fiche trajet'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(appelee, isTrue);
      // L'erreur (404, fiche introuvable dans ce test) est gérée sans crash — l'écran reste
      // affiché, jamais d'exception non gérée remontée au framework de test.
      expect(find.text('Trajet A'), findsOneWidget);

      // Consultation seule depuis la phase 37 (recentrage worker) — aucune action de gestion
      // (créer/modifier/supprimer arrêt ou tâche) n'est exposée par cet écran.
      expect(find.byType(FloatingActionButton), findsNothing);
      expect(find.byIcon(Icons.edit_outlined), findsNothing);
      expect(find.byIcon(Icons.delete_outline), findsNothing);
    },
  );

  testWidgets(
    "l'icône « Fiche client » sur un arrêt déclenche la récupération du PDF de cet arrêt",
    (tester) async {
      var appelee = false;
      await tester.pumpWidget(await _envelopper(onFicheClient: () => appelee = true));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.text('Client Lyon'), findsOneWidget);
      expect(find.byTooltip('Fiche client'), findsOneWidget);

      await tester.tap(find.byTooltip('Fiche client'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(appelee, isTrue);
      expect(find.text('Client Lyon'), findsOneWidget);
    },
  );

  testWidgets(
    "les contraintes du lieu rattaché à un arrêt s'affichent comme avertissement informatif "
    '(voir docs/phase/phase-28-clients-contraintes-trajet.md)',
    (tester) async {
      await tester.pumpWidget(await _envelopper(arretRattacheAUnLieu: true));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.textContaining('Hauteur de quai max 120'), findsOneWidget);
      expect(find.textContaining('PL max 19000'), findsOneWidget);
    },
  );

  testWidgets(
    "aucun avertissement n'est affiché pour un arrêt sans lieu rattaché ou dont le lieu n'a "
    'aucune contrainte renseignée',
    (tester) async {
      await tester.pumpWidget(await _envelopper());
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.textContaining('Contraintes du lieu'), findsNothing);
    },
  );

  group(
    'rôle-gating de « Signaler une perte » '
    '(voir docs/phase/phase-40-declaration-perte-produit.md)',
    () {
      testWidgets(
        'un compte EMPLOYE voit l\'action sur une tâche DÉPÔT/RÉCUPÉRATION mais pas sur une '
        'tâche CHARGEMENT/DÉCHARGEMENT',
        (tester) async {
          await tester.pumpWidget(
            await _envelopper(avecTaches: true, role: 'employe'),
          );
          await tester.pump();
          await tester.pump(const Duration(milliseconds: 100));

          expect(find.byTooltip('Signaler une perte'), findsOneWidget);
        },
      );

      testWidgets(
        'un compte RESPONSABLE_LOGISTIQUE ne voit jamais l\'action (utilise le web pour '
        'valider/rejeter)',
        (tester) async {
          await tester.pumpWidget(
            await _envelopper(avecTaches: true, role: 'responsable_logistique'),
          );
          await tester.pump();
          await tester.pump(const Duration(milliseconds: 100));

          expect(find.byTooltip('Signaler une perte'), findsNothing);
        },
      );

      testWidgets(
        "l'action, tapée par un EMPLOYE, ouvre le formulaire de déclaration pour la bonne tâche",
        (tester) async {
          await tester.pumpWidget(
            await _envelopper(avecTaches: true, role: 'employe'),
          );
          await tester.pump();
          await tester.pump(const Duration(milliseconds: 100));

          await tester.tap(find.byTooltip('Signaler une perte'));
          await tester.pumpAndSettle();

          expect(find.text('Signaler une perte'), findsOneWidget);
        },
      );
    },
  );

  group(
    'rôle-gating de « Signaler une observation » '
    '(voir docs/phase/phase-41-capture-terrain-validation-qr.md)',
    () {
      testWidgets(
        'un compte EMPLOYE voit l\'action sur une tâche DÉPÔT/RÉCUPÉRATION mais pas sur une '
        'tâche CHARGEMENT/DÉCHARGEMENT',
        (tester) async {
          await tester.pumpWidget(
            await _envelopper(avecTaches: true, role: 'employe'),
          );
          await tester.pump();
          await tester.pump(const Duration(milliseconds: 100));

          expect(find.byTooltip('Signaler une observation'), findsOneWidget);
        },
      );

      testWidgets(
        'un compte RESPONSABLE_LOGISTIQUE ne voit jamais l\'action (utilise le web pour '
        'valider/rejeter)',
        (tester) async {
          await tester.pumpWidget(
            await _envelopper(avecTaches: true, role: 'responsable_logistique'),
          );
          await tester.pump();
          await tester.pump(const Duration(milliseconds: 100));

          expect(find.byTooltip('Signaler une observation'), findsNothing);
        },
      );

      testWidgets(
        "l'action, tapée par un EMPLOYE, ouvre le formulaire de capture terrain pour la bonne "
        'tâche',
        (tester) async {
          await tester.pumpWidget(
            await _envelopper(avecTaches: true, role: 'employe'),
          );
          await tester.pump();
          await tester.pump(const Duration(milliseconds: 100));

          await tester.tap(find.byTooltip('Signaler une observation'));
          await tester.pumpAndSettle();

          expect(find.text('Signaler'), findsOneWidget);
        },
      );
    },
  );

  group(
    'QR de fin de tournée (voir docs/phase/phase-41-capture-terrain-validation-qr.md)',
    () {
      testWidgets(
        "le bouton n'apparaît pas quand la mission parente n'est pas terminée",
        (tester) async {
          await tester.pumpWidget(
            await _envelopper(role: 'employe', missionStatut: 'en_cours'),
          );
          await tester.pump();
          await tester.pump(const Duration(milliseconds: 100));

          expect(
            find.byTooltip('Afficher le QR de fin de tournée'),
            findsNothing,
          );
        },
      );

      testWidgets(
        "le bouton apparaît et ouvre l'écran QR quand la mission parente est terminée, pour "
        'un compte EMPLOYE',
        (tester) async {
          await tester.pumpWidget(
            await _envelopper(role: 'employe', missionStatut: 'terminee'),
          );
          await tester.pump();
          await tester.pump(const Duration(milliseconds: 100));

          expect(
            find.byTooltip('Afficher le QR de fin de tournée'),
            findsOneWidget,
          );

          await tester.tap(find.byTooltip('Afficher le QR de fin de tournée'));
          await tester.pumpAndSettle();

          expect(find.text('QR de fin de tournée'), findsOneWidget);
        },
      );

      testWidgets(
        'le bouton apparaît aussi pour un compte RESPONSABLE_LOGISTIQUE quand la mission est '
        'terminée — jamais restreint par rôle, contrairement à « Signaler »',
        (tester) async {
          await tester.pumpWidget(
            await _envelopper(
              role: 'responsable_logistique',
              missionStatut: 'terminee',
            ),
          );
          await tester.pump();
          await tester.pump(const Duration(milliseconds: 100));

          expect(
            find.byTooltip('Afficher le QR de fin de tournée'),
            findsOneWidget,
          );
        },
      );
    },
  );
}
