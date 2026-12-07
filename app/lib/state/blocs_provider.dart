import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/bloc.dart';
import 'async_value.dart';

class BlocsProvider extends ChangeNotifier {
  BlocsProvider(this._repository);

  final CubiqqRepository _repository;

  AsyncValue<List<Bloc>> _etat = const AsyncInactif();
  AsyncValue<List<Bloc>> get etat => _etat;

  bool _corbeille = false;
  bool get corbeille => _corbeille;

  Future<void> charger({bool corbeille = false}) async {
    _corbeille = corbeille;
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final blocs = await _repository.listerBlocs(corbeille: corbeille);
      _etat = AsyncDonnees(blocs);
    } on ApiException catch (e) {
      _etat = AsyncErreur(e.message);
    } on ErreurReseau catch (e) {
      _etat = AsyncErreur(e.message);
    }
    notifyListeners();
  }

  Future<String?> creer(Bloc bloc) async {
    try {
      await _repository.creerBloc(bloc);
      await charger(corbeille: _corbeille);
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }

  Future<String?> modifier(String id, Bloc bloc) async {
    try {
      await _repository.modifierBloc(id, bloc);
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
      await _repository.mettreBlocALaCorbeille(id);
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
      await _repository.restaurerBloc(id);
      await charger(corbeille: _corbeille);
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }
}
