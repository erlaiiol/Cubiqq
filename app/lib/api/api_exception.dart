/// Erreur renvoyée par l'API — porte le code HTTP et le message déjà formaté côté serveur
/// (voir api/exceptions.py : jamais de détail interne exposé, le message est donc toujours
/// affichable tel quel à l'utilisateur).
class ApiException implements Exception {
  const ApiException(this.statusCode, this.message);

  final int statusCode;
  final String message;

  bool get estNonAutorise => statusCode == 401;
  bool get estInterdit => statusCode == 403;
  bool get estIntrouvable => statusCode == 404;

  @override
  String toString() => message;
}

/// Levée quand la requête n'a pas pu joindre le serveur du tout (pas de réseau, serveur
/// injoignable) — distincte d'une erreur HTTP applicative (voir development-rules.md :
/// tous les états réseau doivent être gérés explicitement côté app).
class ErreurReseau implements Exception {
  const ErreurReseau([this.message = 'Impossible de joindre le serveur.']);

  final String message;

  @override
  String toString() => message;
}
