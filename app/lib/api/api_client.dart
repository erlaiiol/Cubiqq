import 'dart:convert';
import 'dart:io' show Platform;
import 'dart:typed_data' show Uint8List;

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart' show MediaType;

import 'api_exception.dart';

/// URL de base de l'API. Priorité à `--dart-define=API_BASE_URL=...` (voir Makefile, cibles
/// `dev`/`prod`/`demo` : chacune lance l'app avec une URL différente, ex. un port dédié pour
/// ne pas mélanger les données de démo avec celles de dev). À défaut, résolue selon la
/// plateforme — l'émulateur Android ne peut pas joindre `localhost` de la machine hôte, il
/// faut passer par `10.0.2.2` (voir https://developer.android.com/studio/run/emulator-networking).
const String _urlBaseDefinie = String.fromEnvironment('API_BASE_URL');

String _urlBaseParDefaut() {
  if (_urlBaseDefinie.isNotEmpty) return _urlBaseDefinie;
  if (kIsWeb) return 'http://localhost:8000';
  if (Platform.isAndroid) return 'http://10.0.2.2:8000';
  return 'http://localhost:8000';
}

/// Client HTTP unique vers l'API Cubiqq — porte le jeton d'authentification (persisté de
/// façon sécurisée, voir development-rules.md : pas de secret en clair) et centralise la
/// traduction des réponses en `ApiException`/`ErreurReseau` explicites.
class ApiClient {
  ApiClient({
    String? baseUrl,
    http.Client? httpClient,
    FlutterSecureStorage? storage,
  }) : baseUrl = baseUrl ?? _urlBaseParDefaut(),
       _http = httpClient ?? http.Client(),
       _storage = storage ?? const FlutterSecureStorage();

  final String baseUrl;
  final http.Client _http;

  /// Exposé pour les widgets qui font leur propre requête réseau (ex. `SvgPicture.network`) —
  /// un seul client HTTP partagé pour toute l'app, jamais un `http.Client()` implicite créé
  /// ailleurs (ce qui empêcherait de le substituer en test, voir test/plan_screen_test.dart).
  http.Client get httpClient => _http;
  final FlutterSecureStorage _storage;
  static const _cleJeton = 'cubiqq_jeton_acces';

  String? _jeton;

  Future<void> chargerJetonPersiste() async {
    _jeton = await _storage.read(key: _cleJeton);
  }

  Future<void> definirJeton(String jeton) async {
    _jeton = jeton;
    await _storage.write(key: _cleJeton, value: jeton);
  }

  Future<void> effacerJeton() async {
    _jeton = null;
    await _storage.delete(key: _cleJeton);
  }

  bool get estConnecte => _jeton != null;

  Map<String, String> get enTetesAuth =>
      _jeton == null ? const {} : {'Authorization': 'Bearer $_jeton'};

  Uri _uri(String chemin) => Uri.parse('$baseUrl$chemin');

  Future<dynamic> _traiter(Future<http.Response> Function() requete) async {
    late http.Response reponse;
    try {
      reponse = await requete();
    } on http.ClientException {
      throw const ErreurReseau();
    }

    if (reponse.statusCode >= 200 && reponse.statusCode < 300) {
      if (reponse.body.isEmpty) return null;
      return jsonDecode(utf8.decode(reponse.bodyBytes));
    }

    String message = 'Une erreur est survenue (${reponse.statusCode}).';
    try {
      final corps = jsonDecode(utf8.decode(reponse.bodyBytes));
      final detail = corps is Map ? corps['detail'] : null;
      if (detail is String) {
        message = detail;
      } else if (detail is List && detail.isNotEmpty) {
        message = detail.map((e) => e['msg']).join(', ');
      }
    } catch (_) {
      // Corps non-JSON (ex. erreur réseau intermédiaire) : on garde le message générique.
    }
    throw ApiException(reponse.statusCode, message);
  }

  Future<dynamic> get(String chemin) =>
      _traiter(() => _http.get(_uri(chemin), headers: enTetesAuth));

  Future<dynamic> post(
    String chemin, {
    Map<String, dynamic>? corps,
    bool formulaire = false,
  }) => _traiter(
    () => _http.post(
      _uri(chemin),
      headers: {
        ...enTetesAuth,
        'Content-Type': formulaire
            ? 'application/x-www-form-urlencoded'
            : 'application/json',
      },
      body: formulaire ? corps : jsonEncode(corps),
    ),
  );

  Future<dynamic> put(String chemin, {Map<String, dynamic>? corps}) => _traiter(
    () => _http.put(
      _uri(chemin),
      headers: {...enTetesAuth, 'Content-Type': 'application/json'},
      body: jsonEncode(corps ?? {}),
    ),
  );

  Future<dynamic> delete(String chemin) =>
      _traiter(() => _http.delete(_uri(chemin), headers: enTetesAuth));

  String urlSvg(String chemin) => _uri(chemin).toString();

  /// Récupère un contenu binaire authentifié (PDF, image) sans passer par le décodage JSON de
  /// `_traiter` — voir docs/phase/phase-19-fiches-pdf-logistiques.md (fiches PDF, logo).
  Future<Uint8List> getBytes(String chemin) async {
    late http.Response reponse;
    try {
      reponse = await _http.get(_uri(chemin), headers: enTetesAuth);
    } on http.ClientException {
      throw const ErreurReseau();
    }
    if (reponse.statusCode >= 200 && reponse.statusCode < 300) {
      return reponse.bodyBytes;
    }
    throw ApiException(
      reponse.statusCode,
      'Une erreur est survenue (${reponse.statusCode}).',
    );
  }

  /// Envoi d'un fichier en `multipart/form-data` — utilisé pour l'upload du logo de
  /// l'entreprise (voir docs/phase/phase-19-fiches-pdf-logistiques.md).
  Future<void> putMultipart(
    String chemin, {
    required List<int> octets,
    required String nomFichier,
    required String typeContenu,
  }) async {
    final requete = http.MultipartRequest('PUT', _uri(chemin))
      ..headers.addAll(enTetesAuth)
      ..files.add(
        http.MultipartFile.fromBytes(
          'fichier',
          octets,
          filename: nomFichier,
          contentType: MediaType.parse(typeContenu),
        ),
      );
    late http.Response reponse;
    try {
      reponse = await http.Response.fromStream(await _http.send(requete));
    } on http.ClientException {
      throw const ErreurReseau();
    }
    if (reponse.statusCode < 200 || reponse.statusCode >= 300) {
      String message = 'Une erreur est survenue (${reponse.statusCode}).';
      try {
        final corps = jsonDecode(utf8.decode(reponse.bodyBytes));
        final detail = corps is Map ? corps['detail'] : null;
        if (detail is String) message = detail;
      } catch (_) {
        // Corps non-JSON : on garde le message générique.
      }
      throw ApiException(reponse.statusCode, message);
    }
  }
}
