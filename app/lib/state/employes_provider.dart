import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/employe.dart';
import 'async_value.dart';

class EmployesProvider extends ChangeNotifier {
  EmployesProvider(this._repository);

  final CubiqqRepository _repository;

  AsyncValue<List<Employe>> _etat = const AsyncInactif();
  AsyncValue<List<Employe>> get etat => _etat;

  bool _corbeille = false;
  bool get corbeille => _corbeille;

  Future<void> charger({bool corbeille = false}) async {
    _corbeille = corbeille;
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final employes = await _repository.listerEmployes(corbeille: corbeille);
      _etat = AsyncDonnees(employes);
    } on ApiException catch (e) {
      _etat = AsyncErreur(e.message);
    } on ErreurReseau catch (e) {
      _etat = AsyncErreur(e.message);
    }
    notifyListeners();
  }

  Future<String?> creer(Employe employe) async {
    try {
      await _repository.creerEmploye(employe);
      await charger(corbeille: _corbeille);
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> modifier(String id, Employe employe) async {
    try {
      await _repository.modifierEmploye(id, employe);
      await charger(corbeille: _corbeille);
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> supprimer(String id) async {
    try {
      await _repository.mettreEmployeALaCorbeille(id);
      await charger(corbeille: _corbeille);
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> restaurer(String id) async {
    try {
      await _repository.restaurerEmploye(id);
      await charger(corbeille: _corbeille);
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }
}
