/// Extrait le jeton d'un lien de connexion `cubiqq://lien/<jeton>` (voir
/// docs/phase/phase-26-comptes-equipe-multi-tenant.md) — `null` si le contenu n'a pas cette
/// forme exacte. Partagée entre l'interception du deep link (`main.dart`) et le scan QR (voir
/// docs/phase/phase-27-partage-lien-multi-tenant.md) pour ne jamais dupliquer cette logique.
String? extraireJetonDepuisLien(Uri lien) {
  if (lien.scheme != 'cubiqq' || lien.host != 'lien') return null;
  final jeton = lien.pathSegments.isNotEmpty ? lien.pathSegments.first : '';
  return jeton.isEmpty ? null : jeton;
}

/// Même extraction à partir d'un contenu scanné brut (valeur lue par la caméra) — `null` si le
/// contenu n'est pas une URI valide ou n'a pas la forme d'un lien de connexion Cubiqq.
String? extraireJetonDepuisContenuScanne(String contenu) {
  final lien = Uri.tryParse(contenu);
  return lien == null ? null : extraireJetonDepuisLien(lien);
}
