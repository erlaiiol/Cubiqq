import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/declaration_perte.dart';
import '../models/produit.dart';
import '../models/tache.dart';
import '../state/async_value.dart';
import '../state/blocs_provider.dart';
import '../state/declarations_perte_provider.dart';
import '../theme.dart';

/// Formulaire « Signaler une perte » (voir
/// docs/phase/phase-40-declaration-perte-produit.md) — accessible aux comptes `EMPLOYE`
/// depuis une tâche de dépôt/récupération. La liste de produits proposée est restreinte à la
/// composition des blocs de cette tâche, dérivée côté client depuis [BlocsProvider] (déjà
/// chargé par `TrajetDetailScreen`) : jamais un produit arbitraire, cohérent avec la
/// validation serveur (422 sinon).
///
/// Aucun `ProduitsProvider` n'existe plus dans l'app (retiré en
/// docs/phase/phase-37-recentrage-app-mobile-worker.md) : les noms de produits sont résolus
/// par un appel direct à `CubiqqRepository.listerProduits()`, ponctuel à cet écran, plutôt que
/// de réintroduire ce provider (hors périmètre de la phase 40).
class DeclarationPerteFormScreen extends StatefulWidget {
  const DeclarationPerteFormScreen({
    super.key,
    required this.tache,
    this.libelleContexte,
  });

  final Tache tache;

  /// Résumé lisible (trajet · arrêt) affiché sous le titre, purement informatif.
  final String? libelleContexte;

  @override
  State<DeclarationPerteFormScreen> createState() =>
      _DeclarationPerteFormScreenState();
}

class _DeclarationPerteFormScreenState
    extends State<DeclarationPerteFormScreen> {
  List<Produit>? _produits;
  String? _erreurChargementProduits;
  final Map<String, TextEditingController> _controleurs = {};
  bool _enregistrement = false;

  @override
  void initState() {
    super.initState();
    _chargerProduits();
  }

  Future<void> _chargerProduits() async {
    try {
      final produits = await context.read<CubiqqRepository>().listerProduits();
      if (!mounted) return;
      setState(() => _produits = produits);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _erreurChargementProduits = e.message);
    } on ErreurReseau catch (e) {
      if (!mounted) return;
      setState(() => _erreurChargementProduits = e.message);
    }
  }

  @override
  void dispose() {
    for (final c in _controleurs.values) {
      c.dispose();
    }
    super.dispose();
  }

  TextEditingController _controleurPour(String produitId) =>
      _controleurs.putIfAbsent(produitId, () => TextEditingController());

  /// Union des `produit_id` présents dans la composition des blocs de cette tâche — jamais un
  /// produit arbitraire (même règle que `api/routers/declarations_perte.py::
  /// _verifier_produits_de_la_tache_ou_422`).
  Set<String> _produitIdsEligibles(BlocsProvider blocsProvider) {
    final blocsEtat = blocsProvider.etat;
    final blocs = switch (blocsEtat) {
      AsyncDonnees(:final valeur) => valeur,
      _ => const [],
    };
    final blocsDeLaTache = blocs.where(
      (b) => widget.tache.blocIds.contains(b.id),
    );
    return {
      for (final bloc in blocsDeLaTache)
        for (final ligne in bloc.composition) ligne.produitId,
    };
  }

  bool get _auMoinsUneQuantite => _controleurs.values.any(
    (c) => (int.tryParse(c.text) ?? 0) > 0,
  );

  Future<void> _soumettre() async {
    final lignes = <LigneDeclarationPerte>[
      for (final entree in _controleurs.entries)
        if ((int.tryParse(entree.value.text) ?? 0) > 0)
          LigneDeclarationPerte(
            produitId: entree.key,
            quantitePerdue: int.parse(entree.value.text),
          ),
    ];
    if (lignes.isEmpty) return;

    setState(() => _enregistrement = true);
    final erreur = await context.read<DeclarationsPerteProvider>().creer(
      DeclarationPerte(tacheId: widget.tache.id!, lignes: lignes),
    );
    if (!mounted) return;
    setState(() => _enregistrement = false);

    if (erreur == null) {
      Navigator.of(context).pop();
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Perte déclarée.')),
      );
    } else {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(erreur)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final blocsProvider = context.watch<BlocsProvider>();
    final produitIdsEligibles = _produitIdsEligibles(blocsProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Signaler une perte')),
      body: _construireCorps(blocsProvider, produitIdsEligibles),
    );
  }

  Widget _construireCorps(
    BlocsProvider blocsProvider,
    Set<String> produitIdsEligibles,
  ) {
    if (_erreurChargementProduits != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Text(
            _erreurChargementProduits!,
            style: const TextStyle(color: CubiqqColors.error),
            textAlign: TextAlign.center,
          ),
        ),
      );
    }

    final blocsEnChargement = blocsProvider.etat is AsyncChargement ||
        blocsProvider.etat is AsyncInactif;
    if (_produits == null || blocsEnChargement) {
      return const Center(child: CircularProgressIndicator());
    }

    final produitsEligibles = _produits!
        .where((p) => produitIdsEligibles.contains(p.id))
        .toList();

    return ListView(
      padding: const EdgeInsets.fromLTRB(20, 16, 20, 32),
      children: [
        if (widget.libelleContexte != null) ...[
          Text(
            widget.libelleContexte!,
            style: const TextStyle(
              color: CubiqqColors.textSecondary,
              fontSize: 13,
            ),
          ),
          const SizedBox(height: 12),
        ],
        const Text(
          'PRODUITS',
          style: TextStyle(
            fontSize: 13,
            fontWeight: FontWeight.w800,
            color: CubiqqColors.textSecondary,
            letterSpacing: 0.5,
          ),
        ),
        const SizedBox(height: 6),
        const Text(
          'Indiquez la quantité perdue/cassée pour chaque produit concerné — laissez à 0 '
          'les produits non concernés.',
          style: TextStyle(color: CubiqqColors.textSecondary, fontSize: 12.5, height: 1.4),
        ),
        const SizedBox(height: 16),
        if (produitsEligibles.isEmpty)
          const Padding(
            padding: EdgeInsets.symmetric(vertical: 12),
            child: Text(
              'Aucun produit dans la composition de cette tâche.',
              style: TextStyle(color: CubiqqColors.textSecondary),
            ),
          )
        else
          Card(
            child: Column(
              children: [
                for (final produit in produitsEligibles) ...[
                  if (produit != produitsEligibles.first) const Divider(height: 1),
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                    child: Row(
                      children: [
                        Expanded(
                          child: Text(
                            produit.nom,
                            style: const TextStyle(fontWeight: FontWeight.w600),
                          ),
                        ),
                        const SizedBox(width: 12),
                        SizedBox(
                          width: 80,
                          child: TextFormField(
                            key: Key('quantite_${produit.id}'),
                            controller: _controleurPour(produit.id!),
                            keyboardType: TextInputType.number,
                            textAlign: TextAlign.center,
                            decoration: const InputDecoration(
                              isDense: true,
                              hintText: '0',
                            ),
                            onChanged: (_) => setState(() {}),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ],
            ),
          ),
        const SizedBox(height: 24),
        ElevatedButton(
          onPressed: (!_enregistrement && _auMoinsUneQuantite) ? _soumettre : null,
          child: _enregistrement
              ? const SizedBox(
                  width: 20,
                  height: 20,
                  child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2),
                )
              : const Text('Déclarer la perte'),
        ),
      ],
    );
  }
}
