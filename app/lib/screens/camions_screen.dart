import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/camion.dart';
import '../state/camions_provider.dart';
import '../theme.dart';
import '../widgets/app_top_bar.dart';
import '../widgets/network_state_view.dart';

class CamionsScreen extends StatefulWidget {
  const CamionsScreen({super.key});

  @override
  State<CamionsScreen> createState() => _CamionsScreenState();
}

class _CamionsScreenState extends State<CamionsScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback(
      (_) => context.read<CamionsProvider>().charger(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<CamionsProvider>();

    return Scaffold(
      appBar: appTopBar(context, 'Camions'),
      body: RefreshIndicator(
        onRefresh: () => provider.charger(),
        child: NetworkStateView(
          valeur: provider.etat,
          onReessayer: provider.charger,
          construireDonnees: (context, camions) {
            if (camions.isEmpty) {
              return ListView(
                children: const [
                  SizedBox(height: 120),
                  Center(
                    child: Text(
                      'Aucun camion pour le moment.',
                      style: TextStyle(color: CubiqqColors.textSecondary),
                    ),
                  ),
                ],
              );
            }
            return ListView.separated(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 96),
              itemCount: camions.length,
              separatorBuilder: (_, _) => const SizedBox(height: 10),
              itemBuilder: (context, i) => _CamionCard(camion: camions[i]),
            );
          },
        ),
      ),
    );
  }
}

class _CamionCard extends StatelessWidget {
  const _CamionCard({required this.camion});

  final Camion camion;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              width: 48,
              height: 48,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                color: CubiqqColors.navy,
                borderRadius: BorderRadius.circular(14),
              ),
              child: const Icon(
                Icons.local_shipping_rounded,
                color: Colors.white,
              ),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Flexible(
                        child: Text(
                          camion.nom,
                          style: const TextStyle(
                            fontWeight: FontWeight.w700,
                            fontSize: 16,
                          ),
                        ),
                      ),
                      if (camion.statut != StatutCamion.enService) ...[
                        const SizedBox(width: 8),
                        _badgeStatut(camion.statut),
                      ],
                    ],
                  ),
                  const SizedBox(height: 8),
                  Row(
                    children: [
                      _spec(
                        'Dimensions',
                        '${camion.longueurIntCm.toStringAsFixed(0)}×'
                            '${camion.largeurIntCm.toStringAsFixed(0)}×'
                            '${camion.hauteurIntCm.toStringAsFixed(0)} cm',
                      ),
                      const SizedBox(width: 20),
                      _spec(
                        'Poids max',
                        '${camion.poidsMaxKg.toStringAsFixed(0)} kg',
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _badgeStatut(StatutCamion statut) {
    final couleur = statut == StatutCamion.horsService
        ? CubiqqColors.error
        : CubiqqColors.textSecondary;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: couleur.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(999),
      ),
      child: Text(
        statut.libelle,
        style: TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w700,
          color: couleur,
        ),
      ),
    );
  }

  Widget _spec(String label, String valeur) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label.toUpperCase(),
          style: const TextStyle(
            fontSize: 10.5,
            color: CubiqqColors.textSecondary,
            letterSpacing: 0.3,
          ),
        ),
        Text(
          valeur,
          style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700),
        ),
      ],
    );
  }
}
