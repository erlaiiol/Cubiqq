import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/lieu.dart';
import 'async_value.dart';

/// Lecture seule (voir `lib/models/lieu.dart`) — charge la liste des lieux pour permettre
/// l'affichage des contraintes d'un lieu rattaché à un arrêt/bloc (voir
/// `TrajetDetailScreen`), sans écran de création/édition dédié à ce stade.
class LieuxProvider extends ChangeNotifier {
  LieuxProvider(this._repository);

  final CubiqqRepository _repository;

  AsyncValue<List<Lieu>> _etat = const AsyncInactif();
  AsyncValue<List<Lieu>> get etat => _etat;

  Future<void> charger() async {
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final lieux = await _repository.listerLieux();
      _etat = AsyncDonnees(lieux);
    } on ApiException catch (e) {
      _etat = AsyncErreur(e.message);
    } on ErreurReseau catch (e) {
      _etat = AsyncErreur(e.message);
    }
    notifyListeners();
  }
}
