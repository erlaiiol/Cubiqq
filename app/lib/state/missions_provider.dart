import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/mission.dart';
import 'async_value.dart';

class MissionsProvider extends ChangeNotifier {
  MissionsProvider(this._repository);

  final CubiqqRepository _repository;

  AsyncValue<List<Mission>> _etat = const AsyncInactif();
  AsyncValue<List<Mission>> get etat => _etat;

  Future<void> charger() async {
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final missions = await _repository.listerMissions();
      _etat = AsyncDonnees(missions);
    } on ApiException catch (e) {
      _etat = AsyncErreur(e.message);
    } on ErreurReseau catch (e) {
      _etat = AsyncErreur(e.message);
    }
    notifyListeners();
  }

  Future<String?> creer(Mission mission) async {
    try {
      await _repository.creerMission(mission);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> modifier(String id, Mission mission) async {
    try {
      await _repository.modifierMission(id, mission);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> supprimer(String id) async {
    try {
      await _repository.mettreMissionALaCorbeille(id);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> restaurer(String id) async {
    try {
      await _repository.restaurerMission(id);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> demarrer(String id) async {
    try {
      await _repository.demarrerMission(id);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> cloturer(String id) async {
    try {
      await _repository.cloturerMission(id);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }
}
