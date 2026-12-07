import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/tache.dart';
import 'async_value.dart';

class TachesProvider extends ChangeNotifier {
  TachesProvider(this._repository);

  final CubiqqRepository _repository;

  AsyncValue<List<Tache>> _etat = const AsyncInactif();
  AsyncValue<List<Tache>> get etat => _etat;

  /// La tâche telle que renvoyée par le serveur au dernier `creer`/`modifier` réussi — porte
  /// notamment `avertissementsStock` (voir docs/phase/phase-18-disponibilite-stock-produit.md),
  /// un champ calculé côté serveur, absent de la liste rechargée par `charger()`.
  Tache? derniereTacheEnregistree;

  Future<void> charger() async {
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final taches = await _repository.listerTaches();
      _etat = AsyncDonnees(taches);
    } on ApiException catch (e) {
      _etat = AsyncErreur(e.message);
    } on ErreurReseau catch (e) {
      _etat = AsyncErreur(e.message);
    }
    notifyListeners();
  }

  Future<String?> creer(Tache tache) async {
    try {
      derniereTacheEnregistree = await _repository.creerTache(tache);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> modifier(String id, Tache tache) async {
    try {
      derniereTacheEnregistree = await _repository.modifierTache(id, tache);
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
      await _repository.mettreTacheALaCorbeille(id);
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
      await _repository.restaurerTache(id);
      await charger();
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }
}
