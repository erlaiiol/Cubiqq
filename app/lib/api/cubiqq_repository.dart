import 'dart:typed_data' show Uint8List;

import '../models/arret.dart';
import '../models/bloc.dart';
import '../models/boite.dart';
import '../models/calcul.dart';
import '../models/camion.dart';
import '../models/composition.dart';
import '../models/compte_provisionne.dart';
import '../models/declaration_perte.dart';
import '../models/employe.dart';
import '../models/incident_operationnel.dart';
import '../models/journee.dart';
import '../models/lieu.dart';
import '../models/mission.dart';
import '../models/observation_client.dart';
import '../models/observation_lieu.dart';
import '../models/produit.dart';
import '../models/statistiques.dart';
import '../models/tache.dart';
import '../models/trajet.dart';
import '../models/utilisateur.dart';
import 'api_client.dart';
import 'api_exception.dart';

/// Couche d'accès aux données typée, au-dessus du client HTTP brut — les écrans/providers ne
/// manipulent jamais de JSON directement.
class CubiqqRepository {
  CubiqqRepository(this._client);

  final ApiClient _client;

  ApiClient get client => _client;

  Future<Utilisateur> connecter(String email, String motDePasse) async {
    final json = await _client.post(
      '/auth/connexion',
      formulaire: true,
      corps: {'username': email, 'password': motDePasse},
    );
    await _client.definirJeton(json['access_token'] as String);
    return moi();
  }

  Future<Utilisateur> moi() async {
    final json = await _client.get('/auth/moi');
    return Utilisateur.depuisJson(json as Map<String, dynamic>);
  }

  Future<Utilisateur> modifierPreferences({
    double? margeCm,
    double? margeVolumeRatio,
  }) async {
    final json = await _client.put(
      '/auth/moi/preferences',
      corps: {'marge_cm': margeCm, 'marge_volume_ratio': margeVolumeRatio},
    );
    return Utilisateur.depuisJson(json as Map<String, dynamic>);
  }

  Future<void> deconnecter() => _client.effacerJeton();

  /// Connexion par lien réutilisable d'un compte provisionné (voir
  /// docs/phase/phase-26-comptes-equipe-multi-tenant.md) — public côté serveur,
  /// intercepté depuis un deep link `cubiqq://lien/<jeton>`.
  Future<Utilisateur> connecterParLien(String jeton) async {
    final json = await _client.post('/auth/lien/$jeton');
    await _client.definirJeton(json['access_token'] as String);
    return moi();
  }

  Future<List<CompteProvisionne>> listerComptesProvisionnes() async {
    final json = await _client.get('/comptes-provisionnes') as List;
    return json
        .map((e) => CompteProvisionne.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<CompteProvisionneCree> creerCompteProvisionne({
    String? libelle,
    required int dureeExpirationJours,
  }) async {
    final json = await _client.post(
      '/comptes-provisionnes',
      corps: {
        'libelle': libelle,
        'duree_expiration_jours': dureeExpirationJours,
      },
    );
    return CompteProvisionneCree.depuisJson(json as Map<String, dynamic>);
  }

  Future<void> revoquerCompteProvisionne(String id) =>
      _client.post('/comptes-provisionnes/$id/revoquer');

  Future<void> reactiverCompteProvisionne(String id) =>
      _client.post('/comptes-provisionnes/$id/reactiver');

  Future<List<Camion>> listerCamions() async {
    final json = await _client.get('/camions') as List;
    return json
        .map((e) => Camion.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Camion> creerCamion(Camion camion) async {
    final json = await _client.post(
      '/camions',
      corps: camion.versJsonEcriture(),
    );
    return Camion.depuisJson(json as Map<String, dynamic>);
  }

  Future<Camion> modifierCamion(String id, Camion camion) async {
    final json = await _client.put(
      '/camions/$id',
      corps: camion.versJsonEcriture(),
    );
    return Camion.depuisJson(json as Map<String, dynamic>);
  }

  Future<void> supprimerCamion(String id) => _client.delete('/camions/$id');

  Future<List<Bloc>> listerBlocs({bool corbeille = false}) async {
    final json = await _client.get('/blocs?corbeille=$corbeille') as List;
    return json.map((e) => Bloc.depuisJson(e as Map<String, dynamic>)).toList();
  }

  Future<Bloc> creerBloc(Bloc bloc) async {
    final json = await _client.post('/blocs', corps: bloc.versJsonEcriture());
    return Bloc.depuisJson(json as Map<String, dynamic>);
  }

  Future<Bloc> modifierBloc(String id, Bloc bloc) async {
    final json = await _client.put(
      '/blocs/$id',
      corps: bloc.versJsonEcriture(),
    );
    return Bloc.depuisJson(json as Map<String, dynamic>);
  }

  Future<Bloc> mettreBlocALaCorbeille(String id) async {
    final json = await _client.delete('/blocs/$id');
    return Bloc.depuisJson(json as Map<String, dynamic>);
  }

  Future<Bloc> restaurerBloc(String id) async {
    final json = await _client.post('/blocs/$id/restaurer');
    return Bloc.depuisJson(json as Map<String, dynamic>);
  }

  /// Voir docs/phase/phase-17-produits-et-boites.md — devine la taille/le poids d'un bloc à
  /// partir d'une composition produits/quantités, sans jamais modifier de bloc en base.
  Future<EstimationComposition> estimerCompositionBloc(
    List<LigneComposition> composition, {
    String? blocIdExclu,
  }) async {
    final json = await _client.post(
      '/blocs/estimer-composition',
      corps: {
        'composition': composition.map((l) => l.versJson()).toList(),
        'bloc_id_exclu': ?blocIdExclu,
      },
    );
    return EstimationComposition.depuisJson(json as Map<String, dynamic>);
  }

  // --- Produits (voir docs/phase/phase-17-produits-et-boites.md) -------------------------

  Future<List<Produit>> listerProduits({bool corbeille = false}) async {
    final json = await _client.get('/produits?corbeille=$corbeille') as List;
    return json
        .map((e) => Produit.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Produit> creerProduit(Produit produit) async {
    final json = await _client.post(
      '/produits',
      corps: produit.versJsonEcriture(),
    );
    return Produit.depuisJson(json as Map<String, dynamic>);
  }

  Future<Produit> modifierProduit(String id, Produit produit) async {
    final json = await _client.put(
      '/produits/$id',
      corps: produit.versJsonEcriture(),
    );
    return Produit.depuisJson(json as Map<String, dynamic>);
  }

  Future<Produit> mettreProduitALaCorbeille(String id) async {
    final json = await _client.delete('/produits/$id');
    return Produit.depuisJson(json as Map<String, dynamic>);
  }

  Future<Produit> restaurerProduit(String id) async {
    final json = await _client.post('/produits/$id/restaurer');
    return Produit.depuisJson(json as Map<String, dynamic>);
  }

  // --- Lieux (voir docs/phase/phase-28-clients-contraintes-trajet.md) --------------------
  //
  // Lecture seule côté app mobile : aucun écran de création/édition n'existe encore ici (voir
  // `lib/models/lieu.dart`), seule la liste sert à afficher les contraintes d'un lieu déjà
  // rattaché à un arrêt/bloc (créé via l'API ou la future app web manager).

  Future<List<Lieu>> listerLieux() async {
    final json = await _client.get('/lieux') as List;
    return json.map((e) => Lieu.depuisJson(e as Map<String, dynamic>)).toList();
  }

  // --- Boîtes ------------------------------------------------------------------------------

  Future<List<Boite>> listerBoites({bool corbeille = false}) async {
    final json = await _client.get('/boites?corbeille=$corbeille') as List;
    return json.map((e) => Boite.depuisJson(e as Map<String, dynamic>)).toList();
  }

  Future<Boite> creerBoite(Boite boite) async {
    final json = await _client.post('/boites', corps: boite.versJsonEcriture());
    return Boite.depuisJson(json as Map<String, dynamic>);
  }

  Future<Boite> modifierBoite(String id, Boite boite) async {
    final json = await _client.put(
      '/boites/$id',
      corps: boite.versJsonEcriture(),
    );
    return Boite.depuisJson(json as Map<String, dynamic>);
  }

  Future<Boite> mettreBoiteALaCorbeille(String id) async {
    final json = await _client.delete('/boites/$id');
    return Boite.depuisJson(json as Map<String, dynamic>);
  }

  Future<Boite> restaurerBoite(String id) async {
    final json = await _client.post('/boites/$id/restaurer');
    return Boite.depuisJson(json as Map<String, dynamic>);
  }

  Future<Calcul> lancerCalcul({
    String? missionId,
    List<String>? camionIds,
    List<String>? blocIds,
    List<String>? ordreDestinations,
  }) async {
    final json = await _client.post(
      '/calculs',
      corps: {
        'mission_id': ?missionId,
        'camion_ids': ?camionIds,
        'bloc_ids': ?blocIds,
        'ordre_destinations': ?ordreDestinations,
      },
    );
    return Calcul.depuisJson(json as Map<String, dynamic>);
  }

  Future<List<Calcul>> listerCalculs() async {
    final json = await _client.get('/calculs') as List;
    return json
        .map((e) => Calcul.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Calcul> obtenirCalcul(String id) async {
    final json = await _client.get('/calculs/$id');
    return Calcul.depuisJson(json as Map<String, dynamic>);
  }

  String urlVueDessus(String calculId, String camionId, {int? etape}) => _client.urlSvg(
    '/calculs/$calculId/camions/$camionId/vue-dessus.svg${etape != null ? '?etape=$etape' : ''}',
  );

  String urlVueArriere(String calculId, String camionId, {int? etape}) => _client.urlSvg(
    '/calculs/$calculId/camions/$camionId/vue-arriere.svg${etape != null ? '?etape=$etape' : ''}',
  );

  // --- Journées (voir docs/phase/phase-6-missions-trajets.md) --------------------------

  Future<List<Journee>> listerJournees({bool corbeille = false}) async {
    final json = await _client.get('/journees?corbeille=$corbeille') as List;
    return json
        .map((e) => Journee.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Journee> creerJournee(Journee journee) async {
    final json = await _client.post(
      '/journees',
      corps: journee.versJsonEcriture(),
    );
    return Journee.depuisJson(json as Map<String, dynamic>);
  }

  Future<Journee> modifierJournee(String id, Journee journee) async {
    final json = await _client.put(
      '/journees/$id',
      corps: journee.versJsonEcriture(),
    );
    return Journee.depuisJson(json as Map<String, dynamic>);
  }

  Future<Journee> mettreJourneeALaCorbeille(String id) async {
    final json = await _client.delete('/journees/$id');
    return Journee.depuisJson(json as Map<String, dynamic>);
  }

  Future<Journee> restaurerJournee(String id) async {
    final json = await _client.post('/journees/$id/restaurer');
    return Journee.depuisJson(json as Map<String, dynamic>);
  }

  // --- Employés --------------------------------------------------------------------------

  Future<List<Employe>> listerEmployes({bool corbeille = false}) async {
    final json = await _client.get('/employes?corbeille=$corbeille') as List;
    return json
        .map((e) => Employe.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Employe> creerEmploye(Employe employe) async {
    final json = await _client.post(
      '/employes',
      corps: employe.versJsonEcriture(),
    );
    return Employe.depuisJson(json as Map<String, dynamic>);
  }

  Future<Employe> modifierEmploye(String id, Employe employe) async {
    final json = await _client.put(
      '/employes/$id',
      corps: employe.versJsonEcriture(),
    );
    return Employe.depuisJson(json as Map<String, dynamic>);
  }

  Future<Employe> mettreEmployeALaCorbeille(String id) async {
    final json = await _client.delete('/employes/$id');
    return Employe.depuisJson(json as Map<String, dynamic>);
  }

  Future<Employe> restaurerEmploye(String id) async {
    final json = await _client.post('/employes/$id/restaurer');
    return Employe.depuisJson(json as Map<String, dynamic>);
  }

  // --- Missions --------------------------------------------------------------------------

  Future<List<Mission>> listerMissions({bool corbeille = false}) async {
    final json = await _client.get('/missions?corbeille=$corbeille') as List;
    return json
        .map((e) => Mission.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Mission> creerMission(Mission mission) async {
    final json = await _client.post(
      '/missions',
      corps: mission.versJsonEcriture(),
    );
    return Mission.depuisJson(json as Map<String, dynamic>);
  }

  Future<Mission> modifierMission(String id, Mission mission) async {
    final json = await _client.put(
      '/missions/$id',
      corps: mission.versJsonEcriture(),
    );
    return Mission.depuisJson(json as Map<String, dynamic>);
  }

  Future<Mission> mettreMissionALaCorbeille(String id) async {
    final json = await _client.delete('/missions/$id');
    return Mission.depuisJson(json as Map<String, dynamic>);
  }

  /// Voir docs/phase/phase-13-planification-automatique.md — génère automatiquement
  /// trajet/arrêts/tâches pour une mission fraîchement créée, sans trajet.
  Future<Calcul> planifierMission(
    String missionId, {
    required List<String> blocIds,
    required List<String> camionIds,
    required List<String> arrets,
  }) async {
    final json = await _client.post(
      '/missions/$missionId/planifier',
      corps: {
        'bloc_ids': blocIds,
        'camion_ids_disponibles': camionIds,
        'arrets': arrets,
      },
    );
    return Calcul.depuisJson(json as Map<String, dynamic>);
  }

  Future<Mission> restaurerMission(String id) async {
    final json = await _client.post('/missions/$id/restaurer');
    return Mission.depuisJson(json as Map<String, dynamic>);
  }

  Future<Mission> demarrerMission(String id) async {
    final json = await _client.post('/missions/$id/demarrer');
    return Mission.depuisJson(json as Map<String, dynamic>);
  }

  Future<Mission> cloturerMission(String id) async {
    final json = await _client.post('/missions/$id/cloturer');
    return Mission.depuisJson(json as Map<String, dynamic>);
  }

  // --- Trajets ---------------------------------------------------------------------------

  Future<List<Trajet>> listerTrajets({bool corbeille = false}) async {
    final json = await _client.get('/trajets?corbeille=$corbeille') as List;
    return json
        .map((e) => Trajet.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Trajet> creerTrajet(Trajet trajet) async {
    final json = await _client.post(
      '/trajets',
      corps: trajet.versJsonEcriture(),
    );
    return Trajet.depuisJson(json as Map<String, dynamic>);
  }

  Future<Trajet> modifierTrajet(String id, Trajet trajet) async {
    final json = await _client.put(
      '/trajets/$id',
      corps: trajet.versJsonEcriture(),
    );
    return Trajet.depuisJson(json as Map<String, dynamic>);
  }

  Future<Trajet> mettreTrajetALaCorbeille(String id) async {
    final json = await _client.delete('/trajets/$id');
    return Trajet.depuisJson(json as Map<String, dynamic>);
  }

  Future<Trajet> restaurerTrajet(String id) async {
    final json = await _client.post('/trajets/$id/restaurer');
    return Trajet.depuisJson(json as Map<String, dynamic>);
  }

  // --- Arrêts ----------------------------------------------------------------------------

  Future<List<Arret>> listerArrets({bool corbeille = false}) async {
    final json = await _client.get('/arrets?corbeille=$corbeille') as List;
    return json
        .map((e) => Arret.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Arret> creerArret(Arret arret) async {
    final json = await _client.post('/arrets', corps: arret.versJsonEcriture());
    return Arret.depuisJson(json as Map<String, dynamic>);
  }

  Future<Arret> modifierArret(String id, Arret arret) async {
    final json = await _client.put(
      '/arrets/$id',
      corps: arret.versJsonEcriture(),
    );
    return Arret.depuisJson(json as Map<String, dynamic>);
  }

  Future<Arret> mettreArretALaCorbeille(String id) async {
    final json = await _client.delete('/arrets/$id');
    return Arret.depuisJson(json as Map<String, dynamic>);
  }

  Future<Arret> restaurerArret(String id) async {
    final json = await _client.post('/arrets/$id/restaurer');
    return Arret.depuisJson(json as Map<String, dynamic>);
  }

  // --- Tâches ----------------------------------------------------------------------------

  Future<List<Tache>> listerTaches({bool corbeille = false}) async {
    final json = await _client.get('/taches?corbeille=$corbeille') as List;
    return json
        .map((e) => Tache.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<Tache> creerTache(Tache tache) async {
    final json = await _client.post('/taches', corps: tache.versJsonEcriture());
    return Tache.depuisJson(json as Map<String, dynamic>);
  }

  Future<Tache> modifierTache(String id, Tache tache) async {
    final json = await _client.put(
      '/taches/$id',
      corps: tache.versJsonEcriture(),
    );
    return Tache.depuisJson(json as Map<String, dynamic>);
  }

  Future<Tache> mettreTacheALaCorbeille(String id) async {
    final json = await _client.delete('/taches/$id');
    return Tache.depuisJson(json as Map<String, dynamic>);
  }

  Future<Tache> restaurerTache(String id) async {
    final json = await _client.post('/taches/$id/restaurer');
    return Tache.depuisJson(json as Map<String, dynamic>);
  }

  // --- Fiches PDF et logo (voir docs/phase/phase-19-fiches-pdf-logistiques.md) ------------

  Future<Uint8List> obtenirFicheTrajetPdf(String trajetId) =>
      _client.getBytes('/trajets/$trajetId/fiche-trajet.pdf');

  Future<Uint8List> obtenirFicheClientPdf(String arretId) =>
      _client.getBytes('/arrets/$arretId/fiche-client.pdf');

  /// `null` si aucun logo n'est configuré (état normal, pas une erreur) — jamais d'exception
  /// pour ce cas précis.
  Future<Uint8List?> obtenirLogo() async {
    try {
      return await _client.getBytes('/entreprise/logo');
    } on ApiException catch (e) {
      if (e.estIntrouvable) return null;
      rethrow;
    }
  }

  Future<void> definirLogo(
    Uint8List octets, {
    required String nomFichier,
    required String typeContenu,
  }) => _client.putMultipart(
    '/entreprise/logo',
    octets: octets,
    nomFichier: nomFichier,
    typeContenu: typeContenu,
  );

  Future<void> supprimerLogo() => _client.delete('/entreprise/logo');

  // --- Statistiques (voir docs/phase/phase-21-statistiques-comptables.md) ----------------

  Future<StatistiquesComptables> obtenirStatistiquesComptables({
    required DateTime debut,
    required DateTime fin,
  }) async {
    String iso(DateTime d) => d.toIso8601String().split('T').first;
    final json = await _client.get(
      '/statistiques/comptabilite?debut=${iso(debut)}&fin=${iso(fin)}',
    );
    return StatistiquesComptables.depuisJson(json as Map<String, dynamic>);
  }

  // --- Déclarations de perte (voir docs/phase/phase-40-declaration-perte-produit.md) -----

  Future<DeclarationPerte> creerDeclarationPerte(
    DeclarationPerte declaration,
  ) async {
    final json = await _client.post(
      '/declarations-perte',
      corps: declaration.versJsonEcriture(),
    );
    return DeclarationPerte.depuisJson(json as Map<String, dynamic>);
  }

  Future<List<DeclarationPerte>> listerDeclarationsPerte({
    String? tacheId,
    String? statut,
  }) async {
    final parametres = <String, String>{
      'tache_id': ?tacheId,
      'statut': ?statut,
    };
    final requete = parametres.isEmpty
        ? '/declarations-perte'
        : '/declarations-perte?${Uri(queryParameters: parametres).query}';
    final json = await _client.get(requete) as List;
    return json
        .map((e) => DeclarationPerte.depuisJson(e as Map<String, dynamic>))
        .toList();
  }

  // --- Capture terrain : observations et incidents (voir
  // docs/phase/phase-41-capture-terrain-validation-qr.md) — ouverture ciblée au rôle `EMPLOYE`
  // en création seulement, aucune liste/lecture exposée côté mobile (validation/rejet restent
  // réservés au web, même principe que les déclarations de perte ci-dessus).

  Future<ObservationClient> creerObservationClient(
    String clientId,
    ObservationClient observation,
  ) async {
    final json = await _client.post(
      '/clients/$clientId/observations',
      corps: observation.versJsonEcriture(),
    );
    return ObservationClient.depuisJson(json as Map<String, dynamic>);
  }

  Future<ObservationLieu> creerObservationLieu(
    String lieuId,
    ObservationLieu observation,
  ) async {
    final json = await _client.post(
      '/lieux/$lieuId/observations',
      corps: observation.versJsonEcriture(),
    );
    return ObservationLieu.depuisJson(json as Map<String, dynamic>);
  }

  Future<IncidentOperationnel> creerIncident(
    IncidentOperationnel incident,
  ) async {
    final json = await _client.post(
      '/incidents',
      corps: incident.versJsonEcriture(),
    );
    return IncidentOperationnel.depuisJson(json as Map<String, dynamic>);
  }
}
