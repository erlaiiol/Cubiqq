import 'dart:convert';
import 'dart:math';
import 'dart:typed_data' show Uint8List;

import 'package:flutter/services.dart' show rootBundle;
import 'package:http/http.dart' as http;
import 'package:pdf/pdf.dart';
import 'package:pdf/widgets.dart' as pw;

/// Client HTTP factice pour la démo Android locale/hors-ligne (voir Makefile, cible
/// `demo-android`, et `scripts/exporter_demo_locale.py`) : aucune requête ne quitte jamais
/// l'appareil, tout est servi depuis les données embarquées dans l'app
/// (`assets/demo_locale/`). Injecté à la place d'un vrai `http.Client` dans `ApiClient` (voir
/// main.dart, `--dart-define=MODE_LOCAL=true`) — reproduit les mêmes formes JSON que l'API
/// réelle (capturées telles quelles par le script d'export) pour qu'aucun écran/provider n'ait
/// besoin de savoir qu'il tourne hors-ligne.
///
/// Les vues 2D (SVG) et les calculs déjà présents dans l'export sont servis tels quels (vrai
/// rendu du moteur, capturé au moment de l'export). Un calcul lancé sur des données créées en
/// direct pendant la démo (nouveau bloc/camion/mission) déclenche en revanche
/// [_calculerPlanLocal] — une heuristique très simplifiée, pas le vrai moteur CP-SAT
/// (`engine/placement.py`, impossible à embarquer sur téléphone) — jamais confondue avec un
/// vrai résultat : voir l'avertissement explicite posé dans son résultat.
class LocalDemoHttpClient extends http.BaseClient {
  LocalDemoHttpClient._(this._demoEmail, this._demoMotDePasse, Map<String, dynamic> donnees)
    : _utilisateur = Map<String, dynamic>.from(donnees['utilisateur'] as Map),
      _entreprise = donnees['entreprise'] != null
          ? Map<String, dynamic>.from(donnees['entreprise'] as Map)
          : null,
      _store = {
        for (final ressource in _toutesLesRessources)
          // `donnees[ressource] as List? ?? const []` : `clients`/`lieux` (voir
          // docs/phase/phase-28-clients-contraintes-trajet.md) peuvent être absents d'un
          // export généré avant l'ajout de ces ressources — jamais bloquant, juste vide.
          ressource: List<Map<String, dynamic>>.from(
            (donnees[ressource] as List? ?? const []).map(
              (e) => Map<String, dynamic>.from(e as Map),
            ),
          ),
      };

  static const _toutesLesRessources = [
    'camions',
    'blocs',
    'produits',
    'boites',
    'clients',
    'lieux',
    'journees',
    'employes',
    'missions',
    'trajets',
    'arrets',
    'taches',
    'calculs',
  ];

  static const _ressourcesCorbeille = {
    'journees',
    'employes',
    'missions',
    'trajets',
    'arrets',
    'taches',
    'blocs',
    'produits',
    'boites',
    'clients',
    'lieux',
  };

  static Future<LocalDemoHttpClient> charger({
    required String demoEmail,
    required String demoMotDePasse,
  }) async {
    final texte = await rootBundle.loadString('assets/demo_locale/donnees.json');
    return LocalDemoHttpClient._(
      demoEmail,
      demoMotDePasse,
      jsonDecode(texte) as Map<String, dynamic>,
    );
  }

  final String _demoEmail;
  final String _demoMotDePasse;
  Map<String, dynamic> _utilisateur;
  // `{"logo_fichier": ..., "logo_type_mime": ...}` (voir
  // scripts/exporter_demo_locale.py) ou `null` si aucun logo n'est configuré — jamais dans
  // `_store` (ce n'est pas une ressource multipliable, voir api/models.py::EntrepriseORM).
  final Map<String, dynamic>? _entreprise;
  final Map<String, List<Map<String, dynamic>>> _store;
  final Random _random = Random();
  pw.MemoryImage? _logoImage;
  bool _logoImageCharge = false;

  String _uuid() {
    String hex(int n) => List.generate(n, (_) => _random.nextInt(16).toRadixString(16)).join();
    return '${hex(8)}-${hex(4)}-4${hex(3)}-'
        '${(8 + _random.nextInt(4)).toRadixString(16)}${hex(3)}-${hex(12)}';
  }

  // --- Routage --------------------------------------------------------------------------

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    final segments = request.url.pathSegments;
    final methode = request.method;
    final corpsBrut = request is http.Request && request.bodyBytes.isNotEmpty
        ? request.body
        : null;

    if (segments.isEmpty) return _erreur(404, 'Route inconnue.');

    if (segments[0] == 'auth') return _gererAuth(segments, methode, corpsBrut);

    if (segments[0] == 'calculs') {
      if (segments.length == 5 &&
          segments[2] == 'camions' &&
          (segments[4] == 'vue-dessus.svg' || segments[4] == 'vue-arriere.svg')) {
        return _servirSvg(
          segments[1],
          segments[3],
          segments[4],
          request.url.queryParameters['etape'],
        );
      }
      if (segments.length == 1 && methode == 'GET') return _json(_store['calculs']!);
      if (segments.length == 1 && methode == 'POST') {
        return _lancerCalcul(jsonDecode(corpsBrut ?? '{}') as Map<String, dynamic>);
      }
      if (segments.length == 2 && methode == 'GET') {
        for (final calcul in _store['calculs']!) {
          if (calcul['id'] == segments[1]) return _json(calcul);
        }
        return _erreur(404, 'Calcul introuvable.');
      }
      return _erreur(404, 'Route inconnue.');
    }

    if (segments[0] == 'missions' && segments.length == 3 && methode == 'POST') {
      return _gererActionMission(segments[1], segments[2]);
    }

    // Fiches PDF et logo (voir docs/phase/phase-23-demo-android-enrichie.md) — interceptées
    // avant le routeur générique de corbeille ci-dessous, sinon `trajets`/`arrets` (qui y sont
    // enregistrées) avaleraient ces chemins à 3 segments et répondraient 404.
    if (segments[0] == 'trajets' &&
        segments.length == 3 &&
        segments[2] == 'fiche-trajet.pdf' &&
        methode == 'GET') {
      return _genererFicheTrajetPdf(segments[1]);
    }
    if (segments[0] == 'arrets' &&
        segments.length == 3 &&
        segments[2] == 'fiche-client.pdf' &&
        methode == 'GET') {
      return _genererFicheClientPdf(segments[1]);
    }
    if (segments[0] == 'entreprise' && segments.length == 2 && segments[1] == 'logo') {
      return _gererLogoEntreprise(methode);
    }

    final corpsJson = corpsBrut != null
        ? jsonDecode(corpsBrut) as Map<String, dynamic>
        : null;

    if (segments[0] == 'camions') {
      return _gererCamions(methode, segments.sublist(1), corpsJson);
    }
    if (_ressourcesCorbeille.contains(segments[0])) {
      return _gererRessourceCorbeille(
        segments[0],
        methode,
        segments.sublist(1),
        request.url,
        corpsJson,
      );
    }
    return _erreur(404, 'Route inconnue.');
  }

  // --- Auth -------------------------------------------------------------------------------

  Future<http.StreamedResponse> _gererAuth(
    List<String> segments,
    String methode,
    String? corpsBrut,
  ) async {
    if (segments.length == 2 && segments[1] == 'connexion' && methode == 'POST') {
      final champs = Uri.splitQueryString(corpsBrut ?? '');
      if (champs['username'] != _demoEmail || champs['password'] != _demoMotDePasse) {
        return _erreur(401, 'Email ou mot de passe incorrect.');
      }
      return _json({'access_token': 'jeton-demo-locale'});
    }
    if (segments.length == 2 && segments[1] == 'moi' && methode == 'GET') {
      return _json(_utilisateur);
    }
    if (segments.length == 3 &&
        segments[1] == 'moi' &&
        segments[2] == 'preferences' &&
        methode == 'PUT') {
      final corps = jsonDecode(corpsBrut ?? '{}') as Map<String, dynamic>;
      _utilisateur = {..._utilisateur, ...corps};
      return _json(_utilisateur);
    }
    return _erreur(404, 'Route inconnue.');
  }

  // --- CRUD générique (journées/employés/missions/trajets/arrêts/tâches/blocs) -----------
  //
  // Ces 7 ressources partagent exactement la même forme (corbeille via `supprime_le` +
  // `/restaurer`, voir docs/phase/phase-6-missions-trajets.md/phase-7-cycle-vie-blocs.md) —
  // un seul gestionnaire paramétré plutôt que 7 quasi-doublons.

  Future<http.StreamedResponse> _gererRessourceCorbeille(
    String ressource,
    String methode,
    List<String> segments,
    Uri uri,
    Map<String, dynamic>? corps,
  ) async {
    final liste = _store[ressource]!;

    if (segments.isEmpty) {
      if (methode == 'GET') {
        final corbeille = uri.queryParameters['corbeille'] == 'true';
        return _json(liste.where((r) => (r['supprime_le'] != null) == corbeille).toList());
      }
      if (methode == 'POST') {
        final ligne = {...corps!, 'id': _uuid(), 'supprime_le': null, ..._champsParDefaut(ressource, corps)};
        liste.add(ligne);
        return _json(ligne, status: 201);
      }
    } else if (segments.length == 1) {
      final index = liste.indexWhere((r) => r['id'] == segments[0]);
      if (index == -1) return _erreur(404, 'Introuvable.');
      if (methode == 'GET') return _json(liste[index]);
      if (methode == 'PUT') {
        liste[index] = {...liste[index], ...corps!};
        return _json(liste[index]);
      }
      if (methode == 'DELETE') {
        liste[index] = {
          ...liste[index],
          'supprime_le': DateTime.now().toUtc().toIso8601String(),
        };
        return _json(liste[index]);
      }
    } else if (segments.length == 2 && segments[1] == 'restaurer' && methode == 'POST') {
      final index = liste.indexWhere((r) => r['id'] == segments[0]);
      if (index == -1) return _erreur(404, 'Introuvable dans la corbeille.');
      liste[index] = {...liste[index], 'supprime_le': null};
      return _json(liste[index]);
    }
    return _erreur(404, 'Route inconnue.');
  }

  /// Champs par défaut non fournis à l'écriture mais requis en lecture — miroir minimal des
  /// valeurs par défaut posées côté serveur (`api/models.py`).
  Map<String, dynamic> _champsParDefaut(String ressource, Map<String, dynamic> corps) {
    switch (ressource) {
      case 'blocs':
        return {
          if (corps['statut'] == null) 'statut': 'a_la_maison',
          if (corps['volume_m3'] == null)
            'volume_m3':
                (corps['longueur_cm'] as num) *
                (corps['largeur_cm'] as num) *
                (corps['hauteur_cm'] as num) /
                1e6,
        };
      case 'missions':
        return {if (corps['statut'] == null) 'statut': 'planifiee'};
      default:
        return const {};
    }
  }

  // --- Camions (pas de corbeille — suppression définitive, voir api/routers/camions.py) ---

  Future<http.StreamedResponse> _gererCamions(
    String methode,
    List<String> segments,
    Map<String, dynamic>? corps,
  ) async {
    final liste = _store['camions']!;
    if (segments.isEmpty) {
      if (methode == 'GET') return _json(liste);
      if (methode == 'POST') {
        final ligne = {
          ...corps!,
          'id': _uuid(),
          'contraintes': corps['contraintes'] ?? <String>[],
          'contraintes_essieux': corps['contraintes_essieux'] ?? <String>[],
          'essieux': corps['essieux'] ?? <dynamic>[],
          'volume_utile_m3':
              corps['volume_utile_m3'] ??
              (corps['longueur_int_cm'] as num) *
                  (corps['largeur_int_cm'] as num) *
                  (corps['hauteur_int_cm'] as num) /
                  1e6,
        };
        liste.add(ligne);
        return _json(ligne, status: 201);
      }
    } else if (segments.length == 1) {
      final index = liste.indexWhere((r) => r['id'] == segments[0]);
      if (index == -1) return _erreur(404, 'Camion introuvable.');
      if (methode == 'GET') return _json(liste[index]);
      if (methode == 'PUT') {
        liste[index] = {...liste[index], ...corps!};
        return _json(liste[index]);
      }
      if (methode == 'DELETE') {
        liste.removeAt(index);
        return _vide();
      }
    }
    return _erreur(404, 'Route inconnue.');
  }

  // --- Cycle de vie des missions (démarrer/clôturer/restaurer/planifier) -----------------

  Future<http.StreamedResponse> _gererActionMission(String missionId, String action) async {
    final liste = _store['missions']!;
    final index = liste.indexWhere((m) => m['id'] == missionId);
    if (index == -1) return _erreur(404, 'Mission introuvable.');
    final mission = liste[index];

    switch (action) {
      case 'demarrer':
        if (mission['statut'] != 'planifiee') {
          return _erreur(409, 'La mission doit être planifiée pour démarrer.');
        }
        liste[index] = {...mission, 'statut': 'en_cours'};
        _mettreAJourStatutBlocs(_blocsDeLaMission(missionId).keys.toSet(), 'en_mission');
        return _json(liste[index]);
      case 'cloturer':
        if (mission['statut'] != 'en_cours') {
          return _erreur(409, 'La mission doit être en cours pour être clôturée.');
        }
        liste[index] = {...mission, 'statut': 'terminee'};
        final parBloc = _blocsDeLaMission(missionId);
        final deposes = parBloc.entries
            .where((e) => e.value.contains('depot'))
            .map((e) => e.key)
            .toSet();
        _mettreAJourStatutBlocs(deposes, 'depose');
        _mettreAJourStatutBlocs(parBloc.keys.toSet().difference(deposes), 'a_la_maison');
        return _json(liste[index]);
      case 'restaurer':
        liste[index] = {...mission, 'supprime_le': null};
        return _json(liste[index]);
      case 'planifier':
        return _erreur(
          409,
          'Planification automatique indisponible en mode démo hors-ligne — construire le '
          'trajet manuellement (arrêts/tâches) puis lancer un calcul depuis la mission.',
        );
      default:
        return _erreur(404, 'Route inconnue.');
    }
  }

  Map<String, Set<String>> _blocsDeLaMission(String missionId) {
    final trajetIds = _store['trajets']!
        .where((t) => t['mission_id'] == missionId && t['supprime_le'] == null)
        .map((t) => t['id'] as String)
        .toSet();
    final resultat = <String, Set<String>>{};
    for (final tache in _store['taches']!) {
      if (tache['supprime_le'] != null || !trajetIds.contains(tache['trajet_id'])) continue;
      for (final blocId in List<String>.from(tache['bloc_ids'] as List? ?? const [])) {
        resultat.putIfAbsent(blocId, () => {}).add(tache['type_tache'] as String);
      }
    }
    return resultat;
  }

  void _mettreAJourStatutBlocs(Set<String> ids, String statut) {
    final liste = _store['blocs']!;
    for (var i = 0; i < liste.length; i++) {
      if (ids.contains(liste[i]['id'])) liste[i] = {...liste[i], 'statut': statut};
    }
  }

  // --- Calculs ----------------------------------------------------------------------------

  Future<http.StreamedResponse> _lancerCalcul(Map<String, dynamic> corps) async {
    final missionId = corps['mission_id'] as String?;
    final camionIdsDemandes = (corps['camion_ids'] as List?)?.cast<String>();
    final blocIdsDemandes = (corps['bloc_ids'] as List?)?.cast<String>();

    List<Map<String, dynamic>> camions;
    List<Map<String, dynamic>> blocs;
    if (missionId != null) {
      final derive = _deriverDepuisMission(missionId);
      camions = camionIdsDemandes != null
          ? _store['camions']!.where((c) => camionIdsDemandes.contains(c['id'])).toList()
          : derive.camions;
      blocs = blocIdsDemandes != null
          ? _store['blocs']!.where((b) => blocIdsDemandes.contains(b['id'])).toList()
          : derive.blocs;
    } else {
      camions = _store['camions']!.where((c) => camionIdsDemandes!.contains(c['id'])).toList();
      blocs = _store['blocs']!.where((b) => blocIdsDemandes!.contains(b['id'])).toList();
    }
    if (blocs.isEmpty) return _erreur(422, 'Aucun bloc à charger.');

    // Un calcul déjà présent dans l'export (donc son vrai rendu SVG) pour exactement la même
    // flotte/les mêmes blocs est réutilisé tel quel plutôt que recalculé localement.
    Map<String, dynamic>? existant;
    final idsCamionsVoulus = camions.map((c) => c['id'] as String).toSet();
    final idsBlocsVoulus = blocs.map((b) => b['id'] as String).toSet();
    for (final calcul in _store['calculs']!) {
      if (_memeEnsemble(calcul['camion_ids'] as List, idsCamionsVoulus) &&
          _memeEnsemble(calcul['bloc_ids'] as List, idsBlocsVoulus)) {
        existant = calcul;
        break;
      }
    }

    final Map<String, dynamic> resultat;
    final String statut;
    if (existant != null) {
      resultat = existant['resultat'] as Map<String, dynamic>;
      statut = existant['statut'] as String;
    } else {
      resultat = _calculerPlanLocal(camions, blocs);
      final unSeulFaisable = (resultat['plans'] as Map<String, dynamic>).values.any(
        (p) => (p as Map)['faisable'] == true,
      );
      statut = unSeulFaisable ? 'succes' : 'echec';
    }

    final calcul = {
      'id': _uuid(),
      'statut': statut,
      'mission_id': missionId,
      'camion_ids': camions.map((c) => c['id']).toList(),
      'bloc_ids': blocs.map((b) => b['id']).toList(),
      'marge_cm': 2.0,
      'marge_volume_ratio': 0.97,
      'resultat': resultat,
      'cree_le': DateTime.now().toUtc().toIso8601String(),
    };
    _store['calculs']!.insert(0, calcul);
    return _json(calcul, status: 201);
  }

  bool _memeEnsemble(List a, Set<String> b) {
    final sa = Set<String>.from(a.map((e) => e.toString()));
    return sa.length == b.length && sa.containsAll(b);
  }

  ({List<Map<String, dynamic>> camions, List<Map<String, dynamic>> blocs}) _deriverDepuisMission(
    String missionId,
  ) {
    final trajetIds = _store['trajets']!
        .where((t) => t['mission_id'] == missionId && t['supprime_le'] == null)
        .map((t) => t['id'] as String)
        .toSet();
    final camionIds = <String>{};
    final blocIds = <String>{};
    for (final tache in _store['taches']!) {
      if (tache['supprime_le'] != null || !trajetIds.contains(tache['trajet_id'])) continue;
      camionIds.add(tache['camion_id'] as String);
      blocIds.addAll(List<String>.from(tache['bloc_ids'] as List? ?? const []));
    }
    return (
      camions: _store['camions']!.where((c) => camionIds.contains(c['id'])).toList(),
      blocs: _store['blocs']!
          .where((b) => blocIds.contains(b['id']) && b['supprime_le'] == null)
          .toList(),
    );
  }

  /// Moteur de démonstration hors-ligne — heuristique glouton (tri par volume décroissant,
  /// empilage en étagères), **pas** le vrai moteur CP-SAT (`engine/placement.py`, impossible à
  /// embarquer sur téléphone). Uniquement utilisé pour un calcul portant sur des données créées
  /// en direct pendant la démo, jamais pour rejouer un calcul déjà exporté (voir
  /// `_lancerCalcul`). Le résultat porte toujours un avertissement explicite à ce sujet.
  Map<String, dynamic> _calculerPlanLocal(
    List<Map<String, dynamic>> camions,
    List<Map<String, dynamic>> blocs,
  ) {
    const margeCm = 2.0;
    const margeVolumeRatio = 0.97;

    final blocsTries = List<Map<String, dynamic>>.from(blocs)
      ..sort((a, b) => _volumeBloc(b).compareTo(_volumeBloc(a)));
    final camionsTries = List<Map<String, dynamic>>.from(camions)
      ..sort((a, b) => _volumeCamion(b).compareTo(_volumeCamion(a)));

    final affectation = <String, String>{};
    final poidsParCamion = <String, double>{};
    final volumeParCamion = <String, double>{};
    final nonAffectes = <String>[];

    for (final bloc in blocsTries) {
      Map<String, dynamic>? cible;
      for (final camion in camionsTries) {
        final camionId = camion['id'] as String;
        final poidsMax = (camion['poids_max_kg'] as num).toDouble();
        final volumeUtile = _volumeCamion(camion) * margeVolumeRatio;
        final poidsBloc = (bloc['poids_kg'] as num).toDouble();
        if ((poidsParCamion[camionId] ?? 0) + poidsBloc <= poidsMax &&
            (volumeParCamion[camionId] ?? 0) + _volumeBloc(bloc) <= volumeUtile) {
          cible = camion;
          break;
        }
      }
      if (cible == null) {
        nonAffectes.add(bloc['id'] as String);
        continue;
      }
      final camionId = cible['id'] as String;
      affectation[bloc['id'] as String] = camionId;
      poidsParCamion[camionId] = (poidsParCamion[camionId] ?? 0) + (bloc['poids_kg'] as num);
      volumeParCamion[camionId] = (volumeParCamion[camionId] ?? 0) + _volumeBloc(bloc);
    }

    final plans = <String, dynamic>{};
    for (final camion in camions) {
      final camionId = camion['id'] as String;
      final blocsDuCamion = blocs.where((b) => affectation[b['id']] == camionId).toList();
      plans[camionId] = _placerDansCamion(camion, blocsDuCamion, margeCm);
    }

    return {
      'affectation': affectation,
      'blocs_non_affectes': nonAffectes,
      'camions_utilises': affectation.values.toSet().toList(),
      'alertes_affectation': nonAffectes.isEmpty
          ? <String>[]
          : [
              'Bloc(s) ne tenant dans aucun camion candidat (calcul de démonstration hors-ligne) : '
                  '${nonAffectes.join(', ')}.',
            ],
      'plans': plans,
    };
  }

  Map<String, dynamic> _placerDansCamion(
    Map<String, dynamic> camion,
    List<Map<String, dynamic>> blocs,
    double margeCm,
  ) {
    final longueur = (camion['longueur_int_cm'] as num).toDouble() - margeCm;
    final largeur = (camion['largeur_int_cm'] as num).toDouble() - margeCm;
    final hauteur = (camion['hauteur_int_cm'] as num).toDouble() - margeCm;

    double x = 0, y = 0, z = 0, longueurCouche = 0, hauteurNiveau = 0;
    final positions = <String, dynamic>{};
    final ordre = <String>[];
    final alertes = <String>[];
    var faisable = true;

    for (final bloc in blocs) {
      final l = (bloc['longueur_cm'] as num).toDouble();
      final la = (bloc['largeur_cm'] as num).toDouble();
      final h = (bloc['hauteur_cm'] as num).toDouble();
      if (l > longueur || la > largeur || h > hauteur) {
        alertes.add(
          "${bloc['identifiant']} ne tient pas dans ${camion['nom']} (calcul de démonstration).",
        );
        faisable = false;
        continue;
      }
      if (y + la > largeur) {
        y = 0;
        x += longueurCouche;
        longueurCouche = 0;
      }
      if (x + l > longueur) {
        x = 0;
        y = 0;
        z += hauteurNiveau;
        hauteurNiveau = 0;
      }
      if (z + h > hauteur) {
        alertes.add(
          "${bloc['identifiant']} ne tient plus dans ${camion['nom']} (calcul de démonstration).",
        );
        faisable = false;
        continue;
      }
      positions[bloc['id'] as String] = {
        'x_cm': x,
        'y_cm': y,
        'z_cm': z,
        'longueur_cm': l,
        'largeur_cm': la,
        'hauteur_cm': h,
      };
      ordre.add(bloc['id'] as String);
      y += la;
      longueurCouche = longueurCouche > l ? longueurCouche : l;
      hauteurNiveau = hauteurNiveau > h ? hauteurNiveau : h;
    }

    const palette = ['#EF476F', '#FFD166', '#06D6A0', '#118AB2', '#073B4C', '#8338EC'];
    final couleurs = <String, String>{
      for (var i = 0; i < ordre.length; i++) ordre[i]: palette[i % palette.length],
    };

    return {
      'faisable': faisable,
      'positions': positions,
      'ordre_chargement': ordre,
      'sequence_chargement': ordre.reversed.toList(),
      'couleurs': couleurs,
      'alertes': alertes,
      'avertissements': [
        "Plan généré par le moteur de démonstration hors-ligne (heuristique simplifiée) — "
            "pas le moteur d'optimisation réel.",
      ],
      'etapes': <dynamic>[],
      'explications': {
        for (final id in ordre)
          id: 'Placé par ordre de volume décroissant (calcul de démonstration hors-ligne).',
      },
    };
  }

  double _volumeBloc(Map<String, dynamic> b) {
    final v = b['volume_m3'];
    if (v != null) return (v as num).toDouble();
    return (b['longueur_cm'] as num) * (b['largeur_cm'] as num) * (b['hauteur_cm'] as num) / 1e6;
  }

  double _volumeCamion(Map<String, dynamic> c) {
    final v = c['volume_utile_m3'];
    if (v != null) return (v as num).toDouble();
    return (c['longueur_int_cm'] as num) *
        (c['largeur_int_cm'] as num) *
        (c['hauteur_int_cm'] as num) /
        1e6;
  }

  // --- Fiches PDF et logo (voir docs/phase/phase-23-demo-android-enrichie.md) -------------
  //
  // Reproduit fidèlement `api/fiches_pdf.py` (logo, titre/sous-titre, tableaux) à partir des
  // données déjà en mémoire (`_store`) — aucune fiche n'est capturée par
  // `scripts/exporter_demo_locale.py` (contrairement aux vues SVG ci-dessous), toujours
  // régénérée en direct pour rester dynamique même si les données de démo changent après coup.

  Map<String, dynamic>? _parId(String ressource, String id) {
    for (final r in _store[ressource]!) {
      if (r['id'] == id) return r;
    }
    return null;
  }

  /// La police core "Helvetica" (`package:pdf`, comme `fpdf2` côté serveur) ne supporte pas le
  /// tiret cadratin "—" — même piège que `api/fiches_pdf.py::_texte_sur` (voir
  /// docs/phase/phase-19-fiches-pdf-logistiques.md), rencontré ici aussi car les noms de
  /// trajet/mission/arrêt de la démo en contiennent ("Nice — tournée complète").
  String _texteSur(String texte) => texte.replaceAll('—', '-').replaceAll('–', '-');

  Future<pw.MemoryImage?> _logoImageOuNull() async {
    if (_logoImageCharge) return _logoImage;
    _logoImageCharge = true;
    final entreprise = _entreprise;
    if (entreprise == null) return null;
    final donnees = await rootBundle.load(
      'assets/demo_locale/${entreprise['logo_fichier']}',
    );
    _logoImage = pw.MemoryImage(donnees.buffer.asUint8List());
    return _logoImage;
  }

  pw.Widget _enTeteFiche(pw.MemoryImage? logo, String titre, String sousTitre) {
    return pw.Column(
      crossAxisAlignment: pw.CrossAxisAlignment.start,
      children: [
        if (logo != null) ...[pw.Image(logo, height: 50), pw.SizedBox(height: 6)],
        pw.Text(titre, style: pw.TextStyle(fontSize: 20, fontWeight: pw.FontWeight.bold)),
        pw.Text(sousTitre, style: const pw.TextStyle(fontSize: 12, color: PdfColors.grey700)),
        pw.SizedBox(height: 10),
      ],
    );
  }

  double _valeurComposition(List<dynamic> composition) {
    var total = 0.0;
    for (final ligne in composition) {
      final produit = _parId('produits', ligne['produit_id'] as String);
      if (produit != null) {
        total +=
            (produit['prix_vente_unitaire_eur'] as num).toDouble() *
            (ligne['quantite'] as num).toInt();
      }
    }
    return total;
  }

  /// Déduplique les blocs par id — un bloc référencé par plusieurs tâches (ex. chargement puis
  /// dépôt) ne doit être compté qu'une fois, même précédent que `api/valorisation.py`.
  double _valeurTaches(List<Map<String, dynamic>> taches) {
    final blocsVus = <String, Map<String, dynamic>>{};
    for (final tache in taches) {
      for (final blocId in List<String>.from(tache['bloc_ids'] as List? ?? const [])) {
        final bloc = _parId('blocs', blocId);
        if (bloc != null && bloc['supprime_le'] == null) blocsVus[blocId] = bloc;
      }
    }
    var total = 0.0;
    for (final bloc in blocsVus.values) {
      total += _valeurComposition(List<dynamic>.from(bloc['composition'] as List? ?? const []));
    }
    return total;
  }

  Future<http.StreamedResponse> _genererFicheTrajetPdf(String trajetId) async {
    final trajet = _parId('trajets', trajetId);
    if (trajet == null) return _erreur(404, 'Trajet introuvable.');
    final mission = _parId('missions', trajet['mission_id'] as String);
    final journee = mission != null
        ? _parId('journees', mission['journee_id'] as String)
        : null;

    final arrets =
        _store['arrets']!
            .where((a) => a['trajet_id'] == trajetId && a['supprime_le'] == null)
            .toList()
          ..sort((a, b) => (a['rang'] as int).compareTo(b['rang'] as int));
    final taches =
        _store['taches']!
            .where((t) => t['trajet_id'] == trajetId && t['supprime_le'] == null)
            .toList()
          ..sort((a, b) => (a['rang'] as int).compareTo(b['rang'] as int));

    final nomsCamions = <String>{};
    for (final t in taches) {
      final camion = _parId('camions', t['camion_id'] as String);
      if (camion != null) nomsCamions.add(_texteSur(camion['nom'] as String));
    }
    final nomsCamionsTries = nomsCamions.toList()..sort();

    final valeur = _valeurTaches(taches);
    final logo = await _logoImageOuNull();

    final doc = pw.Document();
    doc.addPage(
      pw.MultiPage(
        build: (context) => [
          _enTeteFiche(
            logo,
            'Fiche trajet',
            '${_texteSur(trajet['nom'] as String)} - '
                '${_texteSur(mission?['nom'] as String? ?? '')} - '
                '${journee?['date'] ?? ''}',
          ),
          pw.Text(
            'Camion(s) : ${nomsCamionsTries.isEmpty ? 'aucun' : nomsCamionsTries.join(', ')}',
          ),
          pw.Text('Valeur totale transportée : ${valeur.toStringAsFixed(2)} EUR'),
          pw.SizedBox(height: 12),
          pw.TableHelper.fromTextArray(
            headers: const ['#', 'Arrêt', 'Opération(s)'],
            data: [
              for (final arret in arrets)
                [
                  '${(arret['rang'] as int) + 1}',
                  _texteSur(arret['libelle'] as String),
                  (taches
                            .where((t) => t['arret_id'] == arret['id'])
                            .map((t) => t['type_tache'] as String)
                            .toSet()
                            .toList()
                          ..sort())
                      .join(', '),
                ],
            ],
          ),
        ],
      ),
    );
    final bytes = await doc.save();
    return _pdf(bytes);
  }

  ({String nom, int quantite, double prixUnitaireEur, double valeurTotaleEur})
  _ligneQuantite(String produitId, int quantite) {
    final produit = _parId('produits', produitId);
    final nom = produit != null ? _texteSur(produit['nom'] as String) : produitId;
    final prix = produit != null
        ? (produit['prix_vente_unitaire_eur'] as num).toDouble()
        : 0.0;
    return (nom: nom, quantite: quantite, prixUnitaireEur: prix, valeurTotaleEur: prix * quantite);
  }

  List<({String nom, int quantite, double prixUnitaireEur, double valeurTotaleEur})>
  _quantitesParProduit(List<Map<String, dynamic>> tachesDuType) {
    final quantites = <String, int>{};
    for (final tache in tachesDuType) {
      for (final blocId in List<String>.from(tache['bloc_ids'] as List? ?? const [])) {
        final bloc = _parId('blocs', blocId);
        if (bloc == null) continue;
        for (final ligne in List<dynamic>.from(bloc['composition'] as List? ?? const [])) {
          final produitId = ligne['produit_id'] as String;
          final quantite = (ligne['quantite'] as num).toInt();
          quantites[produitId] = (quantites[produitId] ?? 0) + quantite;
        }
      }
    }
    final lignes = quantites.entries
        .map((e) => _ligneQuantite(e.key, e.value))
        .toList()
      ..sort((a, b) => a.nom.compareTo(b.nom));
    return lignes;
  }

  pw.Widget _sectionFicheClient(
    String titre,
    String libelleSignature,
    List<({String nom, int quantite, double prixUnitaireEur, double valeurTotaleEur})> lignes,
  ) {
    final total = lignes.fold<double>(0, (s, l) => s + l.valeurTotaleEur);
    return pw.Padding(
      padding: const pw.EdgeInsets.only(bottom: 18),
      child: pw.Column(
        crossAxisAlignment: pw.CrossAxisAlignment.start,
        children: [
          pw.Text(titre, style: pw.TextStyle(fontSize: 14, fontWeight: pw.FontWeight.bold)),
          pw.SizedBox(height: 6),
          if (lignes.isEmpty)
            pw.Text('(aucun produit renseigné)')
          else
            pw.TableHelper.fromTextArray(
              headers: const ['Produit', 'Quantité', 'Prix unit.', 'Valeur'],
              data: [
                for (final l in lignes)
                  [
                    l.nom,
                    '${l.quantite}',
                    '${l.prixUnitaireEur.toStringAsFixed(2)} EUR',
                    '${l.valeurTotaleEur.toStringAsFixed(2)} EUR',
                  ],
                ['Total', '', '', '${total.toStringAsFixed(2)} EUR'],
              ],
            ),
          pw.SizedBox(height: 10),
          pw.Text('$libelleSignature : ${'_' * 40}'),
          pw.SizedBox(height: 6),
          pw.Text('Commentaire (manquement / erreur constatée) :'),
          pw.Container(
            height: 40,
            width: double.infinity,
            decoration: pw.BoxDecoration(border: pw.Border.all()),
          ),
        ],
      ),
    );
  }

  Future<http.StreamedResponse> _genererFicheClientPdf(String arretId) async {
    final arret = _parId('arrets', arretId);
    if (arret == null) return _erreur(404, 'Arrêt introuvable.');
    final trajet = _parId('trajets', arret['trajet_id'] as String);
    final mission = trajet != null
        ? _parId('missions', trajet['mission_id'] as String)
        : null;
    final journee = mission != null
        ? _parId('journees', mission['journee_id'] as String)
        : null;

    final taches = _store['taches']!
        .where((t) => t['arret_id'] == arretId && t['supprime_le'] == null)
        .toList();

    final logo = await _logoImageOuNull();
    final contenu = <pw.Widget>[
      _enTeteFiche(
        logo,
        'Fiche client',
        '${_texteSur(arret['libelle'] as String)} - '
            '${_texteSur(trajet?['nom'] as String? ?? '')} - '
            '${journee?['date'] ?? ''}',
      ),
    ];

    var auMoinsUneSection = false;
    for (final section in [
      ('depot', 'Produits livrés', 'Signature - bonne réception'),
      ('recuperation', 'Produits récupérés', 'Signature - bon enlèvement'),
    ]) {
      final tachesDuType = taches.where((t) => t['type_tache'] == section.$1).toList();
      if (tachesDuType.isEmpty) continue;
      auMoinsUneSection = true;
      contenu.add(
        _sectionFicheClient(section.$2, section.$3, _quantitesParProduit(tachesDuType)),
      );
    }
    if (!auMoinsUneSection) {
      contenu.add(pw.Text('Aucun dépôt ni récupération enregistré à cet arrêt.'));
    }

    final doc = pw.Document();
    doc.addPage(pw.MultiPage(build: (context) => contenu));
    final bytes = await doc.save();
    return _pdf(bytes);
  }

  Future<http.StreamedResponse> _gererLogoEntreprise(String methode) async {
    if (methode == 'GET') {
      final entreprise = _entreprise;
      if (entreprise == null) return _erreur(404, 'Aucun logo configuré.');
      final donnees = await rootBundle.load(
        'assets/demo_locale/${entreprise['logo_fichier']}',
      );
      return http.StreamedResponse(
        Stream.value(donnees.buffer.asUint8List()),
        200,
        headers: {'content-type': entreprise['logo_type_mime'] as String},
      );
    }
    // PUT/DELETE : la démo hors-ligne est un instantané exporté (voir
    // scripts/exporter_demo_locale.py) — modifier le logo ici serait perdu au prochain export
    // et ne refléterait jamais l'API réelle, contrairement à une simple ressource CRUD.
    return _erreur(
      409,
      'Logo non modifiable en démo hors-ligne — disponible en mode connecté (voir Paramètres).',
    );
  }

  http.StreamedResponse _pdf(Uint8List bytes) => http.StreamedResponse(
    Stream.value(bytes),
    200,
    headers: const {'content-type': 'application/pdf'},
  );

  // --- SVG --------------------------------------------------------------------------------

  Future<http.StreamedResponse> _servirSvg(
    String calculId,
    String camionId,
    String fichierVue,
    String? etapeStr,
  ) async {
    final vue = fichierVue.startsWith('vue-dessus') ? 'dessus' : 'arriere';
    final suffixe = etapeStr != null ? 'etape$etapeStr' : 'complet';
    final chemin = 'assets/demo_locale/svg/${calculId}_${camionId}_${vue}_$suffixe.svg';
    try {
      final data = await rootBundle.load(chemin);
      return http.StreamedResponse(
        Stream.value(data.buffer.asUint8List()),
        200,
        headers: const {'content-type': 'image/svg+xml'},
      );
    } catch (_) {
      return _erreur(404, 'Vue indisponible hors-ligne pour ce calcul.');
    }
  }

  // --- Réponses -----------------------------------------------------------------------------

  http.StreamedResponse _json(dynamic corps, {int status = 200}) {
    final octets = utf8.encode(jsonEncode(corps));
    return http.StreamedResponse(
      Stream.value(octets),
      status,
      headers: const {'content-type': 'application/json'},
    );
  }

  http.StreamedResponse _erreur(int status, String detail) =>
      _json({'detail': detail}, status: status);

  http.StreamedResponse _vide() =>
      http.StreamedResponse(const Stream.empty(), 204);
}
