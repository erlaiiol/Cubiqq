import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/trajet.dart';
import 'async_value.dart';

class TrajetsProvider extends ChangeNotifier {
  TrajetsProvider(this._repository);

  final CubiqqRepository _repository;

  AsyncValue<List<Trajet>> _etat = const AsyncInactif();
  AsyncValue<List<Trajet>> get etat => _etat;

  Future<void> charger() async {
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final trajets = await _repository.listerTrajets();
      _etat = AsyncDonnees(trajets);
    } on ApiException catch (e) {
      _etat = AsyncErreur(e.message);
    } on ErreurReseau catch (e) {
      _etat = AsyncErreur(e.message);
    }
    notifyListeners();
  }

  Future<String?> creer(Trajet trajet) async {
    try {
      await _repository.creerTrajet(trajet);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> modifier(String id, Trajet trajet) async {
    try {
      await _repository.modifierTrajet(id, trajet);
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
      await _repository.mettreTrajetALaCorbeille(id);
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
      await _repository.restaurerTrajet(id);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }
}
