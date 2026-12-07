import 'dart:typed_data' show Uint8List;

import 'package:flutter/material.dart';
import 'package:printing/printing.dart';
import 'package:provider/provider.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/lieu.dart';
import '../models/mission.dart';
import '../state/arrets_provider.dart';
import '../state/async_value.dart';
import '../state/auth_provider.dart';
import '../state/blocs_provider.dart';
import '../state/camions_provider.dart';
import '../state/lieux_provider.dart';
import '../state/missions_provider.dart';
import '../state/taches_provider.dart';
import '../state/trajets_provider.dart';
import '../theme.dart';
import '../widgets/alert_card.dart';
import '../widgets/app_top_bar.dart';
import 'capture_terrain_form_screen.dart';
import 'declaration_perte_form_screen.dart';
import 'trajet_qr_screen.dart';

/// Détail d'un trajet (voir docs/phase/phase-6-missions-trajets.md) : arrêts et tâches
/// ordonnées, en lecture seule — gestion (créer/modifier/supprimer) retirée en
/// [phase 37](../../docs/phase/phase-37-recentrage-app-mobile-worker.md), couverte par le web.
/// Exceptions ajoutées depuis, toutes réservées au rôle `EMPLOYE` (seules écritures ouvertes à
/// ce rôle, voir décision 5 de la phase 40) : déclarer une perte
/// ([phase 40](../../docs/phase/phase-40-declaration-perte-produit.md)) et signaler une
/// observation client/lieu ou un incident opérationnel depuis une tâche de dépôt/récupération
/// ([phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md)). Cette dernière
/// phase ajoute aussi l'affichage (jamais restreint par rôle) du QR de fin de tournée une fois
/// la Mission parente `terminee`.
class TrajetDetailScreen extends StatefulWidget {
  const TrajetDetailScreen({super.key, required this.trajetId});

  final String trajetId;

  @override
  State<TrajetDetailScreen> createState() => _TrajetDetailScreenState();
}

class _TrajetDetailScreenState extends State<TrajetDetailScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<ArretsProvider>().charger();
      context.read<TachesProvider>().charger();
      context.read<CamionsProvider>().charger();
      context.read<LieuxProvider>().charger();
      // Nécessaire pour restreindre le formulaire de déclaration de perte aux produits de la
      // composition des blocs de la tâche (voir docs/phase/phase-40-declaration-perte-produit.md).
      context.read<BlocsProvider>().charger();
      // Nécessaire pour savoir si la mission parente est `terminee` (voir
      // docs/phase/phase-41-capture-terrain-validation-qr.md) — seule condition d'affichage du
      // QR de fin de tournée, jamais un rôle.
      context.read<MissionsProvider>().charger();
    });
  }

  /// Ouvre le dialogue d'impression/partage natif à partir des bytes déjà générés côté
  /// serveur (voir docs/phase/phase-19-fiches-pdf-logistiques.md) — documents indépendants,
  /// jamais fusionnés (fiche trajet vs fiche client).
  Future<void> _imprimer(Future<Uint8List> Function() recupererBytes) async {
    final Uint8List bytes;
    try {
      bytes = await recupererBytes();
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
      return;
    } on ErreurReseau catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
      return;
    }
    await Printing.layoutPdf(onLayout: (_) async => bytes);
  }

  Future<void> _imprimerFicheTrajet() => _imprimer(
    () => context.read<CubiqqRepository>().obtenirFicheTrajetPdf(widget.trajetId),
  );

  Future<void> _imprimerFicheClient(String arretId) => _imprimer(
    () => context.read<CubiqqRepository>().obtenirFicheClientPdf(arretId),
  );

  @override
  Widget build(BuildContext context) {
    final trajetsEtat = context.watch<TrajetsProvider>().etat;
    final trajet = switch (trajetsEtat) {
      AsyncDonnees(:final valeur) =>
        valeur.where((t) => t.id == widget.trajetId).firstOrNull,
      _ => null,
    };

    final arretsEtat = context.watch<ArretsProvider>().etat;
    final arretsDuTrajet = switch (arretsEtat) {
      AsyncDonnees(:final valeur) =>
        (valeur.where((a) => a.trajetId == widget.trajetId).toList()
          ..sort((a, b) => a.rang.compareTo(b.rang))),
      _ => const [],
    };
    final libellesArrets = {for (final a in arretsDuTrajet) a.id!: a.libelle};

    final lieuxEtat = context.watch<LieuxProvider>().etat;
    final lieuxParId = switch (lieuxEtat) {
      AsyncDonnees(:final valeur) => {for (final l in valeur) l.id: l},
      _ => const <String, Lieu>{},
    };

    final tachesEtat = context.watch<TachesProvider>().etat;
    final tachesDuTrajet = switch (tachesEtat) {
      AsyncDonnees(:final valeur) =>
        (valeur.where((t) => t.trajetId == widget.trajetId).toList()
          ..sort((a, b) => a.rang.compareTo(b.rang))),
      _ => const [],
    };

    final camionsEtat = context.watch<CamionsProvider>().etat;
    final nomsCamions = switch (camionsEtat) {
      AsyncDonnees(:final valeur) => {for (final c in valeur) c.id!: c.nom},
      _ => <String, String>{},
    };

    // Voir docs/phase/phase-40-declaration-perte-produit.md : seul un compte `EMPLOYE` peut
    // déclarer une perte, jamais un `RESPONSABLE_LOGISTIQUE` (qui utilise le web pour cela).
    final estEmploye =
        context.watch<AuthProvider>().utilisateur?.estEmploye ?? false;

    // Voir docs/phase/phase-41-capture-terrain-validation-qr.md — le QR de fin de tournée n'est
    // affiché que lorsque la Mission parente est `terminee` (aucun cycle de vie propre au
    // Trajet dans ce projet) ; jamais restreint par rôle, l'affichage d'un QR n'a aucun effet
    // mutateur.
    final missionsEtat = context.watch<MissionsProvider>().etat;
    final missionParente = switch (missionsEtat) {
      AsyncDonnees(:final valeur) =>
        valeur.where((m) => m.id == trajet?.missionId).firstOrNull,
      _ => null,
    };
    final missionTerminee = missionParente?.statut == StatutMission.terminee;

    return Scaffold(
      appBar: appTopBar(
        context,
        trajet?.nom ?? 'Trajet',
        actionsSupplementaires: [
          if (trajet != null)
            IconButton(
              icon: const Icon(Icons.picture_as_pdf_outlined),
              tooltip: 'Fiche trajet',
              onPressed: _imprimerFicheTrajet,
            ),
          if (trajet != null && missionTerminee)
            IconButton(
              icon: const Icon(Icons.qr_code_2_outlined),
              tooltip: 'Afficher le QR de fin de tournée',
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute(
                  builder: (_) =>
                      TrajetQrScreen(trajetId: trajet.id!, nomTrajet: trajet.nom),
                ),
              ),
            ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 96),
        children: [
          if (trajet != null) ...[
            Card(
              color: CubiqqColors.pinkSoft,
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                child: Row(
                  children: [
                    const Icon(Icons.euro_outlined, color: CubiqqColors.pink),
                    const SizedBox(width: 10),
                    Text(
                      'Valeur transportée : '
                      '${trajet.valeurTotaleEur.toStringAsFixed(2)} €',
                      style: const TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 14.5,
                        color: CubiqqColors.pink,
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
          ],
          const Text(
            'ARRÊTS',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w800,
              color: CubiqqColors.textSecondary,
              letterSpacing: 0.5,
            ),
          ),
          if (arretsDuTrajet.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 12),
              child: Text(
                'Aucun arrêt pour le moment.',
                style: TextStyle(color: CubiqqColors.textSecondary),
              ),
            )
          else
            for (final arret in arretsDuTrajet) ...[
              Card(
                child: ListTile(
                  leading: CircleAvatar(
                    radius: 14,
                    backgroundColor: CubiqqColors.pinkSoft,
                    child: Text(
                      '${arret.rang + 1}',
                      style: const TextStyle(
                        color: CubiqqColors.pink,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                  title: Text(arret.libelle),
                  trailing: IconButton(
                    icon: const Icon(
                      Icons.picture_as_pdf_outlined,
                      color: CubiqqColors.textSecondary,
                      size: 20,
                    ),
                    tooltip: 'Fiche client',
                    onPressed: () => _imprimerFicheClient(arret.id!),
                  ),
                ),
              ),
              if (lieuxParId[arret.lieuId]?.aDesContraintes == true)
                AlertCard(
                  message: 'Contraintes du lieu : '
                      '${lieuxParId[arret.lieuId]!.libellesContraintes.join(' · ')}',
                ),
              const SizedBox(height: 8),
            ],
          const SizedBox(height: 20),
          const Text(
            'TÂCHES',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w800,
              color: CubiqqColors.textSecondary,
              letterSpacing: 0.5,
            ),
          ),
          const SizedBox(height: 8),
          if (tachesDuTrajet.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 12),
              child: Text(
                'Aucune tâche pour le moment.',
                style: TextStyle(color: CubiqqColors.textSecondary),
              ),
            )
          else
            for (final tache in tachesDuTrajet) ...[
              Card(
                child: ListTile(
                  leading: const Icon(
                    Icons.local_shipping_outlined,
                    color: CubiqqColors.blueSlate,
                  ),
                  title: Text(
                    tache.typeTache.libelle,
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      fontSize: 14.5,
                    ),
                  ),
                  subtitle: Text(
                    [
                      nomsCamions[tache.camionId] ?? '…',
                      if (tache.arretId != null)
                        libellesArrets[tache.arretId] ?? '…',
                      if (tache.blocIds.isNotEmpty)
                        '${tache.blocIds.length} bloc(s)',
                    ].join(' · '),
                    style: const TextStyle(
                      color: CubiqqColors.textSecondary,
                      fontSize: 12.5,
                    ),
                  ),
                  trailing: (estEmploye && tache.typeTache.necessiteUnArret)
                      ? Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            IconButton(
                              icon: const Icon(
                                Icons.report_problem_outlined,
                                color: CubiqqColors.error,
                                size: 20,
                              ),
                              tooltip: 'Signaler une perte',
                              onPressed: () => Navigator.of(context).push(
                                MaterialPageRoute(
                                  builder: (_) => DeclarationPerteFormScreen(
                                    tache: tache,
                                    libelleContexte: [
                                      if (trajet != null) trajet.nom,
                                      if (tache.arretId != null)
                                        libellesArrets[tache.arretId] ?? '…',
                                    ].join(' · '),
                                  ),
                                ),
                              ),
                            ),
                            IconButton(
                              icon: const Icon(
                                Icons.flag_outlined,
                                color: CubiqqColors.warning,
                                size: 20,
                              ),
                              tooltip: 'Signaler une observation',
                              onPressed: () {
                                final arretDeLaTache = tache.arretId != null
                                    ? arretsDuTrajet
                                          .where((a) => a.id == tache.arretId)
                                          .firstOrNull
                                    : null;
                                final lieuDeLArret = arretDeLaTache?.lieuId != null
                                    ? lieuxParId[arretDeLaTache!.lieuId]
                                    : null;
                                Navigator.of(context).push(
                                  MaterialPageRoute(
                                    builder: (_) => CaptureTerrainFormScreen(
                                      tache: tache,
                                      clientId: lieuDeLArret?.clientId,
                                      lieuId: arretDeLaTache?.lieuId,
                                      libelleContexte: [
                                        if (trajet != null) trajet.nom,
                                        if (tache.arretId != null)
                                          libellesArrets[tache.arretId] ?? '…',
                                      ].join(' · '),
                                    ),
                                  ),
                                );
                              },
                            ),
                          ],
                        )
                      : null,
                ),
              ),
              const SizedBox(height: 8),
            ],
        ],
      ),
    );
  }
}
