import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/arret.dart';
import 'async_value.dart';

class ArretsProvider extends ChangeNotifier {
  ArretsProvider(this._repository);

  final CubiqqRepository _repository;

  AsyncValue<List<Arret>> _etat = const AsyncInactif();
  AsyncValue<List<Arret>> get etat => _etat;

  Future<void> charger() async {
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final arrets = await _repository.listerArrets();
      _etat = AsyncDonnees(arrets);
    } on ApiException catch (e) {
      _etat = AsyncErreur(e.message);
    } on ErreurReseau catch (e) {
      _etat = AsyncErreur(e.message);
    }
    notifyListeners();
  }

  Future<String?> creer(Arret arret) async {
    try {
      await _repository.creerArret(arret);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> modifier(String id, Arret arret) async {
    try {
      await _repository.modifierArret(id, arret);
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
      await _repository.mettreArretALaCorbeille(id);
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
      await _repository.restaurerArret(id);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }
}
