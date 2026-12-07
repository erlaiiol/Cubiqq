import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/journee.dart';
import 'async_value.dart';

class JourneesProvider extends ChangeNotifier {
  JourneesProvider(this._repository);

  final CubiqqRepository _repository;

  AsyncValue<List<Journee>> _etat = const AsyncInactif();
  AsyncValue<List<Journee>> get etat => _etat;

  bool _corbeille = false;
  bool get corbeille => _corbeille;

  Future<void> charger({bool corbeille = false}) async {
    _corbeille = corbeille;
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final journees = await _repository.listerJournees(corbeille: corbeille);
      _etat = AsyncDonnees(journees);
    } on ApiException catch (e) {
      _etat = AsyncErreur(e.message);
    } on ErreurReseau catch (e) {
      _etat = AsyncErreur(e.message);
    }
    notifyListeners();
  }

  Future<String?> creer(Journee journee) async {
    try {
      await _repository.creerJournee(journee);
      await charger(corbeille: _corbeille);
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> modifier(String id, Journee journee) async {
    try {
      await _repository.modifierJournee(id, journee);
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
      await _repository.mettreJourneeALaCorbeille(id);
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
      await _repository.restaurerJournee(id);
      await charger(corbeille: _corbeille);
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }
}
