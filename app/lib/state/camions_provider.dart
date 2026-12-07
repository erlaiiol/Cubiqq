import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/camion.dart';
import 'async_value.dart';

class CamionsProvider extends ChangeNotifier {
  CamionsProvider(this._repository);

  final CubiqqRepository _repository;

  AsyncValue<List<Camion>> _etat = const AsyncInactif();
  AsyncValue<List<Camion>> get etat => _etat;

  Future<void> charger() async {
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final camions = await _repository.listerCamions();
      _etat = AsyncDonnees(camions);
    } on ApiException catch (e) {
      _etat = AsyncErreur(e.message);
    } on ErreurReseau catch (e) {
      _etat = AsyncErreur(e.message);
    }
    notifyListeners();
  }

  Future<String?> creer(Camion camion) async {
    try {
      await _repository.creerCamion(camion);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> modifier(String id, Camion camion) async {
    try {
      await _repository.modifierCamion(id, camion);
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
      await _repository.supprimerCamion(id);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }
}
