import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:provider/provider.dart';

import '../api/cubiqq_repository.dart';
import '../models/bloc.dart';
import '../models/calcul.dart';
import '../models/camion.dart';
import '../state/async_value.dart';
import '../state/blocs_provider.dart';
import '../state/camions_provider.dart';
import '../theme.dart';
import '../utils/remplissage.dart';
import '../widgets/alert_card.dart';
import 'chargement_3d_screen.dart';

enum _VuePlan { dessus, arriere }

/// Consultation du plan de chargement généré (voir docs/phase/phase-4-visualisation.md) :
/// vues dessus/arrière en SVG (rendues côté moteur, `engine/rendering.py`), ordre de
/// chargement, alertes, et un accès à la vue 3D interactive (voir notes de complétion de la
/// phase 5).
class PlanScreen extends StatefulWidget {
  const PlanScreen({super.key, required this.calcul, this.camionIdInitial});

  final Calcul calcul;
  final String? camionIdInitial;

  @override
  State<PlanScreen> createState() => _PlanScreenState();
}

class _PlanScreenState extends State<PlanScreen> {
  late String _camionId;
  _VuePlan _vue = _VuePlan.dessus;
  int? _etapeIndex;

  @override
  void initState() {
    super.initState();
    _camionId =
        widget.camionIdInitial ?? widget.calcul.resultat.camionsUtilises.first;
    _etapeIndex = _etapeIndexInitiale(_camionId);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<BlocsProvider>().charger();
    });
  }

  int? _etapeIndexInitiale(String camionId) {
    final etapes = widget.calcul.resultat.plans[camionId]?.etapes ?? const [];
    return etapes.isEmpty ? null : 0;
  }

  @override
  Widget build(BuildContext context) {
    final repository = context.read<CubiqqRepository>();
    final plan = widget.calcul.resultat.plans[_camionId];
    final camions = context.watch<CamionsProvider>().etat;
    final camionsUtilises = widget.calcul.resultat.camionsUtilises;
    final camionCourant = _trouverCamion(camions, _camionId);

    final blocsEtat = context.watch<BlocsProvider>().etat;
    final blocsParId = switch (blocsEtat) {
      AsyncDonnees(:final valeur) => {for (final b in valeur) b.id!: b},
      _ => <String, Bloc>{},
    };

    return Scaffold(
      appBar: AppBar(
        title: Text(
          'Plan${camionsUtilises.length > 1 ? '' : ' — ${camionsUtilises.first}'}',
        ),
      ),
      body: plan == null
          ? const Center(child: Text('Aucun plan pour ce camion.'))
          : ListView(
              padding: const EdgeInsets.all(20),
              children: [
                if (camionsUtilises.length > 1) ...[
                  DropdownButtonFormField<String>(
                    initialValue: _camionId,
                    decoration: const InputDecoration(labelText: 'Camion'),
                    items: camionsUtilises
                        .map(
                          (id) => DropdownMenuItem(value: id, child: Text(id)),
                        )
                        .toList(),
                    onChanged: (v) => setState(() {
                      _camionId = v!;
                      _etapeIndex = _etapeIndexInitiale(_camionId);
                    }),
                  ),
                  const SizedBox(height: 16),
                ],
                if (plan.etapes.isNotEmpty) ...[
                  _selecteurEtape(plan.etapes),
                  const SizedBox(height: 14),
                  if (camionCourant != null)
                    _jaugeRemplissage(
                      plan.etapes[_etapeIndex ?? 0],
                      camionCourant,
                      blocsParId,
                    ),
                  const SizedBox(height: 14),
                ],
                _segmentedVues(),
                const SizedBox(height: 14),
                GestureDetector(
                  onHorizontalDragEnd: plan.etapes.isNotEmpty
                      ? (details) => _swiperEtape(
                          plan.etapes,
                          details.primaryVelocity ?? 0,
                        )
                      : null,
                  child: Card(
                    child: Padding(
                      padding: const EdgeInsets.all(12),
                      child: AspectRatio(
                        aspectRatio: 1.6,
                        child: SvgPicture.network(
                          _vue == _VuePlan.dessus
                              ? repository.urlVueDessus(
                                  widget.calcul.id,
                                  _camionId,
                                  etape: _etapeIndex,
                                )
                              : repository.urlVueArriere(
                                  widget.calcul.id,
                                  _camionId,
                                  etape: _etapeIndex,
                                ),
                          headers: repository.client.enTetesAuth,
                          httpClient: repository.client.httpClient,
                          placeholderBuilder: (context) => const Center(
                            child: CircularProgressIndicator(
                              color: CubiqqColors.pink,
                            ),
                          ),
                          errorBuilder: (context, error, stackTrace) =>
                              const Center(
                                child: Column(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Icon(
                                      Icons.image_not_supported_outlined,
                                      color: CubiqqColors.textSecondary,
                                    ),
                                    SizedBox(height: 6),
                                    Text(
                                      'Vue indisponible',
                                      style: TextStyle(
                                        color: CubiqqColors.textSecondary,
                                        fontSize: 12,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                        ),
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 10),
                Align(
                  alignment: Alignment.centerRight,
                  child: TextButton.icon(
                    onPressed: () {
                      final camion = camionCourant;
                      if (camion == null) return;
                      Navigator.of(context).push(
                        MaterialPageRoute(
                          builder: (_) => Chargement3DScreen(
                            camion: camion,
                            plan: plan,
                            etapeIndex: _etapeIndex,
                          ),
                        ),
                      );
                    },
                    icon: const Icon(Icons.threed_rotation_rounded, size: 18),
                    label: const Text('Voir en 3D'),
                  ),
                ),
                const SizedBox(height: 8),
                const _SectionTitre('Ordre de chargement'),
                Card(
                  child: Column(
                    children: [
                      for (
                        var i = 0;
                        i < plan.sequenceChargement.length;
                        i++
                      ) ...[
                        if (i > 0) const Divider(height: 1),
                        ListTile(
                          dense: true,
                          leading: CircleAvatar(
                            radius: 12,
                            backgroundColor: const Color(0xFFEEF0F4),
                            child: Text(
                              '${i + 1}',
                              style: const TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.w800,
                                color: CubiqqColors.textSecondary,
                              ),
                            ),
                          ),
                          title: Text(
                            plan.sequenceChargement[i],
                            style: const TextStyle(fontSize: 12.5),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
                if (plan.explications.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  const _SectionTitre('Pourquoi ce placement ?'),
                  Card(
                    child: Column(
                      children: [
                        for (final entree in plan.explications.entries) ...[
                          if (entree.key != plan.explications.keys.first)
                            const Divider(height: 1),
                          ListTile(
                            dense: true,
                            title: Text(
                              entree.key,
                              style: const TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                            subtitle: Text(
                              entree.value,
                              style: const TextStyle(fontSize: 12),
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
                if (plan.avertissements.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  const _SectionTitre('Avertissements'),
                  for (final a in plan.avertissements) AlertCard(message: a),
                ],
                if (plan.alertes.isNotEmpty ||
                    widget.calcul.resultat.alertesAffectation.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  const _SectionTitre('Alertes'),
                  for (final a in widget.calcul.resultat.alertesAffectation)
                    AlertCard(message: a),
                  for (final a in plan.alertes) AlertCard(message: a),
                ],
              ],
            ),
    );
  }

  Camion? _trouverCamion(AsyncValue<List<Camion>> etatCamions, String id) {
    if (etatCamions is! AsyncDonnees<List<Camion>>) return null;
    for (final camion in etatCamions.valeur) {
      if (camion.id == id) return camion;
    }
    return null;
  }

  Widget _selecteurEtape(List<EtapeChargement> etapes) {
    final index = _etapeIndex ?? 0;
    final etape = etapes[index];
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 4),
      decoration: BoxDecoration(
        color: const Color(0xFFEAECF1),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        children: [
          IconButton(
            icon: const Icon(Icons.chevron_left_rounded),
            onPressed: index > 0
                ? () => setState(() => _etapeIndex = index - 1)
                : null,
          ),
          Expanded(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  etape.libelle,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 13.5,
                  ),
                ),
                Text(
                  '${index + 1} / ${etapes.length}',
                  style: const TextStyle(
                    fontSize: 11,
                    color: CubiqqColors.textSecondary,
                  ),
                ),
              ],
            ),
          ),
          IconButton(
            icon: const Icon(Icons.chevron_right_rounded),
            onPressed: index < etapes.length - 1
                ? () => setState(() => _etapeIndex = index + 1)
                : null,
          ),
        ],
      ),
    );
  }

  /// Voir docs/phase/phase-22-remplissage-camion-visualise.md — jauge de remplissage (poids et
  /// volume) à l'étape courante du rejeu, calculée côté client
  /// (`utils/remplissage.dart::calculerTauxRemplissage`) à partir des blocs déjà chargés,
  /// aucun appel réseau supplémentaire.
  Widget _jaugeRemplissage(
    EtapeChargement etape,
    Camion camion,
    Map<String, Bloc> blocsParId,
  ) {
    final taux = calculerTauxRemplissage(
      etape: etape,
      blocsParId: blocsParId,
      camion: camion,
    );
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: const Color(0xFFEAECF1),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        children: [
          _barreRemplissage(
            label: 'Poids',
            ratio: taux.ratioPoids,
            detail:
                '${taux.poidsKg.toStringAsFixed(0)} / '
                '${taux.poidsMaxKg.toStringAsFixed(0)} kg',
          ),
          const SizedBox(height: 10),
          _barreRemplissage(
            label: 'Volume',
            ratio: taux.ratioVolume,
            detail:
                '${taux.volumeM3.toStringAsFixed(1)} / '
                '${taux.volumeUtileM3.toStringAsFixed(1)} m3',
          ),
        ],
      ),
    );
  }

  Color _couleurRemplissage(double ratio) {
    if (ratio > 1.0) return CubiqqColors.error;
    if (ratio > 0.85) return const Color(0xFFF59E0B);
    return const Color(0xFF10B981);
  }

  Widget _barreRemplissage({
    required String label,
    required double ratio,
    required String detail,
  }) {
    final couleur = _couleurRemplissage(ratio);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(
              label,
              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5),
            ),
            Text(
              '${(ratio * 100).toStringAsFixed(0)} %  ·  $detail',
              style: TextStyle(
                fontSize: 11.5,
                fontWeight: FontWeight.w700,
                color: couleur,
              ),
            ),
          ],
        ),
        const SizedBox(height: 4),
        ClipRRect(
          borderRadius: BorderRadius.circular(6),
          child: LinearProgressIndicator(
            value: ratio.clamp(0.0, 1.0),
            minHeight: 8,
            backgroundColor: const Color(0xFFDADEE6),
            valueColor: AlwaysStoppedAnimation<Color>(couleur),
          ),
        ),
      ],
    );
  }

  void _swiperEtape(List<EtapeChargement> etapes, double vitesseHorizontale) {
    final index = _etapeIndex ?? 0;
    // Seuil de vitesse pour éviter de déclencher un changement d'étape sur un simple
    // frôlement — voir `GestureDetector.onHorizontalDragEnd`.
    const seuilVitesse = 200.0;
    if (vitesseHorizontale < -seuilVitesse && index < etapes.length - 1) {
      setState(() => _etapeIndex = index + 1);
    } else if (vitesseHorizontale > seuilVitesse && index > 0) {
      setState(() => _etapeIndex = index - 1);
    }
  }

  Widget _segmentedVues() {
    return Container(
      decoration: BoxDecoration(
        color: const Color(0xFFEAECF1),
        borderRadius: BorderRadius.circular(12),
      ),
      padding: const EdgeInsets.all(3),
      child: Row(
        children: [
          _segment('Vue dessus', _VuePlan.dessus),
          _segment('Vue arrière', _VuePlan.arriere),
        ],
      ),
    );
  }

  Widget _segment(String label, _VuePlan vue) {
    final selectionne = _vue == vue;
    return Expanded(
      child: GestureDetector(
        onTap: () => setState(() => _vue = vue),
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 9),
          decoration: BoxDecoration(
            color: selectionne ? CubiqqColors.surface : Colors.transparent,
            borderRadius: BorderRadius.circular(10),
          ),
          child: Text(
            label,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 13.5,
              fontWeight: FontWeight.w700,
              color: selectionne
                  ? CubiqqColors.navy
                  : CubiqqColors.textSecondary,
            ),
          ),
        ),
      ),
    );
  }
}

class _SectionTitre extends StatelessWidget {
  const _SectionTitre(this.titre);

  final String titre;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Text(
        titre.toUpperCase(),
        style: const TextStyle(
          fontSize: 13,
          fontWeight: FontWeight.w800,
          color: CubiqqColors.textSecondary,
          letterSpacing: 0.5,
        ),
      ),
    );
  }
}
