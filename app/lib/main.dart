import 'dart:async' show StreamSubscription;

import 'package:app_links/app_links.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:provider/provider.dart';

import 'api/api_client.dart';
import 'api/cubiqq_repository.dart';
import 'api/local_demo_http_client.dart';
import 'screens/home_shell.dart';
import 'screens/login_screen.dart';
import 'state/arrets_provider.dart';
import 'state/auth_provider.dart';
import 'state/blocs_provider.dart';
import 'state/camions_provider.dart';
import 'state/capture_terrain_provider.dart';
import 'state/declarations_perte_provider.dart';
import 'state/employes_provider.dart';
import 'state/journees_provider.dart';
import 'state/lieux_provider.dart';
import 'state/missions_provider.dart';
import 'state/taches_provider.dart';
import 'state/trajets_provider.dart';
import 'theme.dart';
import 'utils/lien_connexion.dart';
import 'widgets/network_state_view.dart';

/// Démo Android locale/hors-ligne (voir Makefile, cible `demo-android`) : aucune requête ne
/// quitte jamais l'appareil, tout est servi depuis `assets/demo_locale/` via
/// [LocalDemoHttpClient] — voir ce fichier pour le détail.
const bool _modeLocal = bool.fromEnvironment('MODE_LOCAL');
const String _demoEmailEnv = String.fromEnvironment('DEMO_EMAIL');
const String _demoMotDePasseEnv = String.fromEnvironment('DEMO_MOT_DE_PASSE');

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initializeDateFormatting('fr_FR');
  final httpClient = _modeLocal
      ? await LocalDemoHttpClient.charger(
          demoEmail: _demoEmailEnv,
          demoMotDePasse: _demoMotDePasseEnv,
        )
      : null;
  final repository = CubiqqRepository(
    ApiClient(httpClient: httpClient, baseUrl: _modeLocal ? 'http://demo.local' : null),
  );
  runApp(CubiqqApp(repository: repository));
}

class CubiqqApp extends StatelessWidget {
  const CubiqqApp({super.key, required this.repository});

  final CubiqqRepository repository;

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        Provider.value(value: repository),
        ChangeNotifierProvider(
          create: (_) => AuthProvider(repository)..demarrer(),
        ),
        ChangeNotifierProvider(create: (_) => CamionsProvider(repository)),
        ChangeNotifierProvider(create: (_) => BlocsProvider(repository)),
        ChangeNotifierProvider(create: (_) => JourneesProvider(repository)),
        ChangeNotifierProvider(create: (_) => EmployesProvider(repository)),
        ChangeNotifierProvider(create: (_) => MissionsProvider(repository)),
        ChangeNotifierProvider(create: (_) => TrajetsProvider(repository)),
        ChangeNotifierProvider(create: (_) => ArretsProvider(repository)),
        ChangeNotifierProvider(create: (_) => LieuxProvider(repository)),
        ChangeNotifierProvider(create: (_) => TachesProvider(repository)),
        ChangeNotifierProvider(
          create: (_) => DeclarationsPerteProvider(repository),
        ),
        ChangeNotifierProvider(
          create: (_) => CaptureTerrainProvider(repository),
        ),
      ],
      child: MaterialApp(
        title: 'Cubiqq',
        debugShowCheckedModeBanner: false,
        theme: buildCubiqqTheme(),
        home: const _RacineApp(),
      ),
    );
  }
}

class _RacineApp extends StatefulWidget {
  const _RacineApp();

  @override
  State<_RacineApp> createState() => _RacineAppState();
}

class _RacineAppState extends State<_RacineApp> {
  StreamSubscription<Uri>? _abonnementLiens;

  @override
  void initState() {
    super.initState();
    // Démo locale (voir `_modeLocal` ci-dessus) : aucune requête ne doit jamais quitter
    // l'appareil, un lien de connexion intercepté déclencherait un appel réseau réel.
    if (_modeLocal) return;
    if (kIsWeb) {
      _traiterJetonDepuisUrlWeb();
    } else {
      _ecouterLiensDeConnexion();
    }
  }

  /// Voir docs/phase/phase-39-demo-virtuelle-commerciale.md : sur le web, cette app tourne dans
  /// une `<iframe>` pilotée par la page de démo commerciale, sur la même page que l'iframe du web
  /// manager — ni le deep link natif (`app_links`) ni un scan caméra du QR affiché dans l'autre
  /// iframe (une caméra ne peut pas viser l'écran qu'elle affiche) ne sont utilisables ici. La
  /// page de pilotage ouvre donc directement cette app avec `?jeton=<jeton>` dans l'URL, lu une
  /// seule fois au démarrage, pour déclencher le même appel réel `/auth/lien/{jeton}` que le scan
  /// QR/le lien natif sur mobile.
  void _traiterJetonDepuisUrlWeb() {
    final jeton = Uri.base.queryParameters['jeton'];
    if (jeton == null || jeton.isEmpty) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      context.read<AuthProvider>().connecterParLien(jeton);
    });
  }

  /// Intercepte `cubiqq://lien/<jeton>` (voir
  /// docs/phase/phase-26-comptes-equipe-multi-tenant.md) — schéma personnalisé plutôt qu'un
  /// lien universel iOS/app link Android, aucun domaine réel n'hébergeant ce projet à ce jour.
  Future<void> _ecouterLiensDeConnexion() async {
    final appLinks = AppLinks();
    final lienInitial = await appLinks.getInitialLink();
    if (lienInitial != null) _traiterLien(lienInitial);
    _abonnementLiens = appLinks.uriLinkStream.listen(_traiterLien);
  }

  void _traiterLien(Uri lien) {
    final jeton = extraireJetonDepuisLien(lien);
    if (jeton == null) return;
    context.read<AuthProvider>().connecterParLien(jeton);
  }

  @override
  void dispose() {
    _abonnementLiens?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();
    return NetworkStateView(
      valeur: auth.etat,
      construireDonnees: (context, utilisateur) =>
          utilisateur == null ? const LoginScreen() : const HomeShell(),
    );
  }
}
