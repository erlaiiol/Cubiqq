enum StatutCompteProvisionne {
  actif('actif'),
  revoque('revoque'),
  expire('expire');

  const StatutCompteProvisionne(this.valeur);
  final String valeur;

  static StatutCompteProvisionne depuisValeur(String valeur) =>
      StatutCompteProvisionne.values.firstWhere((s) => s.valeur == valeur);
}

/// Compte `EMPLOYE` provisionné à la volée par un responsable logistique (voir
/// docs/phase/phase-26-comptes-equipe-multi-tenant.md) — jamais le secret en clair, celui-ci
/// n'existe que dans [SecretsCompteProvisionne], renvoyé une seule fois à la création.
class CompteProvisionne {
  const CompteProvisionne({
    required this.id,
    required this.libelle,
    required this.statut,
    required this.expireLe,
    required this.revoqueLe,
    required this.creeLe,
  });

  factory CompteProvisionne.depuisJson(Map<String, dynamic> json) =>
      CompteProvisionne(
        id: json['id'] as String,
        libelle: json['libelle'] as String?,
        statut: StatutCompteProvisionne.depuisValeur(json['statut'] as String),
        expireLe: json['expire_le'] == null
            ? null
            : DateTime.parse(json['expire_le'] as String),
        revoqueLe: json['revoque_le'] == null
            ? null
            : DateTime.parse(json['revoque_le'] as String),
        creeLe: DateTime.parse(json['cree_le'] as String),
      );

  final String id;
  final String? libelle;
  final StatutCompteProvisionne statut;
  final DateTime? expireLe;
  final DateTime? revoqueLe;
  final DateTime creeLe;
}

/// Identifiant/mot de passe/lien de connexion en clair — affichés une seule fois à l'écran,
/// jamais récupérables après coup (voir docs/phase/phase-26-comptes-equipe-multi-tenant.md).
class SecretsCompteProvisionne {
  const SecretsCompteProvisionne({
    required this.identifiant,
    required this.motDePasse,
    required this.lienConnexion,
  });

  factory SecretsCompteProvisionne.depuisJson(Map<String, dynamic> json) =>
      SecretsCompteProvisionne(
        identifiant: json['identifiant'] as String,
        motDePasse: json['mot_de_passe'] as String,
        lienConnexion: json['lien_connexion'] as String,
      );

  final String identifiant;
  final String motDePasse;
  final String lienConnexion;
}

class CompteProvisionneCree {
  const CompteProvisionneCree({required this.compte, required this.secrets});

  factory CompteProvisionneCree.depuisJson(Map<String, dynamic> json) =>
      CompteProvisionneCree(
        compte: CompteProvisionne.depuisJson(
          json['compte'] as Map<String, dynamic>,
        ),
        secrets: SecretsCompteProvisionne.depuisJson(
          json['secrets'] as Map<String, dynamic>,
        ),
      );

  final CompteProvisionne compte;
  final SecretsCompteProvisionne secrets;
}
