/// Une ligne de perte déclarée : `quantitePerdue` unités de `produitId` — miroir Dart de
/// `api.schemas.LigneDeclarationPerte`/`LigneDeclarationPerteLecture` (voir
/// docs/phase/phase-40-declaration-perte-produit.md). `prixAchatUnitaireEurAuMoment` reste
/// `null` tant que la déclaration n'est pas `VALIDEE` — figé côté serveur à la validation,
/// jamais envoyé en écriture.
class LigneDeclarationPerte {
  const LigneDeclarationPerte({
    required this.produitId,
    required this.quantitePerdue,
    this.prixAchatUnitaireEurAuMoment,
  });

  factory LigneDeclarationPerte.depuisJson(Map<String, dynamic> json) =>
      LigneDeclarationPerte(
        produitId: json['produit_id'] as String,
        quantitePerdue: json['quantite_perdue'] as int,
        prixAchatUnitaireEurAuMoment:
            (json['prix_achat_unitaire_eur_au_moment'] as num?)?.toDouble(),
      );

  final String produitId;
  final int quantitePerdue;
  final double? prixAchatUnitaireEurAuMoment;

  Map<String, dynamic> versJson() => {
    'produit_id': produitId,
    'quantite_perdue': quantitePerdue,
  };
}

/// Workflow brouillon → validé/rejeté (voir `api.models.StatutValidationTerrain`, réutilisé
/// tel quel côté serveur pour la phase 41) — nommé spécifiquement ici côté Dart puisque cette
/// phase mobile ne couvre que la déclaration de perte.
enum StatutDeclarationPerte {
  declaree('declaree'),
  validee('validee'),
  rejetee('rejetee');

  const StatutDeclarationPerte(this.valeur);
  final String valeur;

  static StatutDeclarationPerte depuisValeur(String valeur) =>
      StatutDeclarationPerte.values.firstWhere((s) => s.valeur == valeur);
}

/// Miroir Dart de `api.schemas.DeclarationPerteLecture`/`DeclarationPerteEcriture` — une
/// perte produit déclarée par un compte `EMPLOYE` sur une tâche de dépôt/récupération,
/// n'affectant ni le stock ni la marge tant qu'elle n'est pas validée par un
/// `RESPONSABLE_LOGISTIQUE` (voir docs/phase/phase-40-declaration-perte-produit.md).
class DeclarationPerte {
  const DeclarationPerte({
    this.id,
    required this.tacheId,
    required this.lignes,
    this.statut = StatutDeclarationPerte.declaree,
    this.declareParId,
    this.declareLe,
    this.valideParId,
    this.valideLe,
    this.commentaireRejet,
    this.coutTotalEur,
  });

  factory DeclarationPerte.depuisJson(Map<String, dynamic> json) =>
      DeclarationPerte(
        id: json['id'] as String,
        tacheId: json['tache_id'] as String,
        lignes: (json['lignes'] as List)
            .map((e) => LigneDeclarationPerte.depuisJson(e as Map<String, dynamic>))
            .toList(),
        statut: StatutDeclarationPerte.depuisValeur(json['statut'] as String),
        declareParId: json['declare_par_id'] as String?,
        declareLe: json['declare_le'] != null
            ? DateTime.parse(json['declare_le'] as String)
            : null,
        valideParId: json['valide_par_id'] as String?,
        valideLe: json['valide_le'] != null
            ? DateTime.parse(json['valide_le'] as String)
            : null,
        commentaireRejet: json['commentaire_rejet'] as String?,
        coutTotalEur: (json['cout_total_eur'] as num?)?.toDouble(),
      );

  final String? id;
  final String tacheId;
  final List<LigneDeclarationPerte> lignes;
  final StatutDeclarationPerte statut;
  final String? declareParId;
  final DateTime? declareLe;
  final String? valideParId;
  final DateTime? valideLe;
  final String? commentaireRejet;
  // Figé à la validation seulement (voir décision 7 de la phase 40) — `null` tant que
  // `statut != VALIDEE`.
  final double? coutTotalEur;

  bool get estDeclaree => statut == StatutDeclarationPerte.declaree;
  bool get estValidee => statut == StatutDeclarationPerte.validee;
  bool get estRejetee => statut == StatutDeclarationPerte.rejetee;

  Map<String, dynamic> versJsonEcriture() => {
    'tache_id': tacheId,
    'lignes': lignes.map((l) => l.versJson()).toList(),
  };
}
