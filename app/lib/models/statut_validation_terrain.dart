/// Workflow brouillon → validé/rejeté d'une capture terrain saisie par un compte `EMPLOYE` —
/// miroir Dart de `api.models.StatutValidationTerrain` (voir
/// docs/phase/phase-41-capture-terrain-validation-qr.md). Contrairement à
/// `StatutDeclarationPerte` (phase 40, propre à `DeclarationPerte`), ce même enum backend est
/// désormais réutilisé par trois entités supplémentaires (Observation Client, Observation Lieu,
/// Incident Opérationnel) — un seul enum Dart partagé ici plutôt que trois copies identiques.
enum StatutValidationTerrain {
  declaree('declaree'),
  validee('validee'),
  rejetee('rejetee');

  const StatutValidationTerrain(this.valeur);
  final String valeur;

  static StatutValidationTerrain depuisValeur(String valeur) =>
      StatutValidationTerrain.values.firstWhere((s) => s.valeur == valeur);
}
