/// Représente explicitement les quatre états réseau possibles (inactif, chargement, données,
/// erreur) — voir development-rules.md : "tous les états réseau gérés explicitement... jamais
/// d'écran qui reste bloqué ou blanc sans retour utilisateur."
sealed class AsyncValue<T> {
  const AsyncValue();
}

class AsyncInactif<T> extends AsyncValue<T> {
  const AsyncInactif();
}

class AsyncChargement<T> extends AsyncValue<T> {
  const AsyncChargement();
}

class AsyncDonnees<T> extends AsyncValue<T> {
  const AsyncDonnees(this.valeur);
  final T valeur;
}

class AsyncErreur<T> extends AsyncValue<T> {
  const AsyncErreur(this.message);
  final String message;
}
