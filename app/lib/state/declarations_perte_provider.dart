import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/declaration_perte.dart';

/// Voir docs/phase/phase-40-declaration-perte-produit.md — un compte `EMPLOYE` déclare une
/// perte structurée (produit + quantité) sur une tâche de dépôt/récupération, sans effet sur
/// le stock ni la marge tant qu'elle n'est pas validée par un manager (hors périmètre mobile :
/// validation/rejet restent réservés au web).
class DeclarationsPerteProvider extends ChangeNotifier {
  DeclarationsPerteProvider(this._repository);

  final CubiqqRepository _repository;

  Future<String?> creer(DeclarationPerte declaration) async {
    try {
      await _repository.creerDeclarationPerte(declaration);
      return null;
    } on ApiException catch (e) {
      return e.message;
    } on ErreurReseau catch (e) {
      return e.message;
    }
  }
}
