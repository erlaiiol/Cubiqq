import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/incident_operationnel.dart';
import '../models/observation_client.dart';
import '../models/observation_lieu.dart';

/// Voir docs/phase/phase-41-capture-terrain-validation-qr.md — un compte `EMPLOYE` saisit une
/// observation catégorisée sur le client/lieu de l'arrêt en cours, ou un incident opérationnel
/// catégorisé, depuis le contexte d'une tâche. Écritures « fire and forget » comme
/// `DeclarationsPerteProvider` (phase 40) : aucune liste/lecture n'est exposée côté mobile
/// (validation/rejet restent réservés au web) — un seul provider partagé plutôt que trois,
/// les trois créations suivant exactement le même schéma "créer, propager l'erreur telle
/// quelle".
class CaptureTerrainProvider extends ChangeNotifier {
  CaptureTerrainProvider(this._repository);

  final CubiqqRepository _repository;

  Future<String?> creerObservationClient(
    String clientId,
    ObservationClient observation,
  ) => _creer(() => _repository.creerObservationClient(clientId, observation));

  Future<String?> creerObservationLieu(
    String lieuId,
    ObservationLieu observation,
  ) => _creer(() => _repository.creerObservationLieu(lieuId, observation));

  Future<String?> creerIncident(IncidentOperationnel incident) =>
      _creer(() => _repository.creerIncident(incident));

  Future<String?> _creer(Future<void> Function() appel) async {
    try {
      await appel();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }
}
