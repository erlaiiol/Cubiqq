import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/utilisateur.dart';
import 'async_value.dart';

class AuthProvider extends ChangeNotifier {
  AuthProvider(this._repository);

  final CubiqqRepository _repository;

  AsyncValue<Utilisateur?> _etat = const AsyncChargement();
  AsyncValue<Utilisateur?> get etat => _etat;

  Utilisateur? get utilisateur => switch (_etat) {
    AsyncDonnees(:final valeur) => valeur,
    _ => null,
  };

  bool get estConnecte => utilisateur != null;

  Future<void> demarrer() async {
    await _repository.client.chargerJetonPersiste();
    if (!_repository.client.estConnecte) {
      _etat = const AsyncDonnees(null);
      notifyListeners();
      return;
    }
    try {
      final u = await _repository.moi();
      _etat = AsyncDonnees(u);
    } on ApiException {
      await _repository.deconnecter();
      _etat = const AsyncDonnees(null);
    } on ErreurReseau {
      _etat = const AsyncDonnees(null);
    }
    notifyListeners();
  }

  Future<String?> connecter(String email, String motDePasse) async {
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final u = await _repository.connecter(email, motDePasse);
      _etat = AsyncDonnees(u);
      notifyListeners();
      return null;
    } on ApiException catch (e) {
      _etat = AsyncDonnees(utilisateur);
      notifyListeners();
      return e.message;
    } on ErreurReseau catch (e) {
      _etat = AsyncDonnees(utilisateur);
      notifyListeners();
      return e.message;
    }
  }

  /// Connexion depuis un deep link `cubiqq://lien/<jeton>` (voir
  /// docs/phase/phase-26-comptes-equipe-multi-tenant.md) — même forme que [connecter], pour
  /// que `_RacineApp` bascule vers `HomeShell` sans logique supplémentaire.
  Future<String?> connecterParLien(String jeton) async {
    _etat = const AsyncChargement();
    notifyListeners();
    try {
      final u = await _repository.connecterParLien(jeton);
      _etat = AsyncDonnees(u);
      notifyListeners();
      return null;
    } on ApiException catch (e) {
      _etat = AsyncDonnees(utilisateur);
      notifyListeners();
      return e.message;
    } on ErreurReseau catch (e) {
      _etat = AsyncDonnees(utilisateur);
      notifyListeners();
      return e.message;
    }
  }

  Future<void> modifierPreferences({
    double? margeCm,
    double? margeVolumeRatio,
  }) async {
    final u = await _repository.modifierPreferences(
      margeCm: margeCm,
      margeVolumeRatio: margeVolumeRatio,
    );
    _etat = AsyncDonnees(u);
    notifyListeners();
  }

  Future<void> deconnecter() async {
    await _repository.deconnecter();
    _etat = const AsyncDonnees(null);
    notifyListeners();
  }
}
