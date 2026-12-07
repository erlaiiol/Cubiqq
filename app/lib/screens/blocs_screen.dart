import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/bloc.dart';
import '../state/blocs_provider.dart';
import '../theme.dart';
import '../widgets/app_top_bar.dart';
import '../widgets/network_state_view.dart';

/// Consultation du contenu du camion (voir docs/phase/phase-37-recentrage-app-mobile-worker.md :
/// le statut d'un bloc — à la maison / en mission / déposé — EST le contenu/l'évolution du
/// camion). Gestion (créer/modifier/supprimer/corbeille) retirée à cette même phase, couverte
/// par le web.
class BlocsScreen extends StatefulWidget {
  const BlocsScreen({super.key});

  @override
  State<BlocsScreen> createState() => _BlocsScreenState();
}

class _BlocsScreenState extends State<BlocsScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback(
      (_) => context.read<BlocsProvider>().charger(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<BlocsProvider>();

    return Scaffold(
      appBar: appTopBar(context, 'Blocs'),
      body: RefreshIndicator(
        onRefresh: () => provider.charger(),
        child: NetworkStateView(
          valeur: provider.etat,
          onReessayer: provider.charger,
          construireDonnees: (context, blocs) {
            if (blocs.isEmpty) {
              return ListView(
                children: const [
                  SizedBox(height: 120),
                  Center(
                    child: Text(
                      'Aucun bloc pour le moment.',
                      style: TextStyle(color: CubiqqColors.textSecondary),
                    ),
                  ),
                ],
              );
            }
            return ListView.separated(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 96),
              itemCount: blocs.length,
              separatorBuilder: (_, _) => const SizedBox(height: 10),
              itemBuilder: (context, i) => _BlocRow(bloc: blocs[i]),
            );
          },
        ),
      ),
    );
  }
}

class _BlocRow extends StatelessWidget {
  const _BlocRow({required this.bloc});

  final Bloc bloc;

  Color get _couleurStatut => switch (bloc.statut) {
    StatutBloc.aLaMaison => CubiqqColors.textSecondary,
    StatutBloc.enMission => CubiqqColors.pink,
    StatutBloc.depose => CubiqqColors.blueSlate,
  };

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        child: Row(
          children: [
            Container(
              width: 42,
              height: 42,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                color: const Color(0xFFEEF1F6),
                borderRadius: BorderRadius.circular(12),
              ),
              child: const Icon(
                Icons.inventory_2_outlined,
                color: CubiqqColors.blueSlate,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    '${bloc.identifiant} · ${bloc.typeMobilite.libelle}',
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      fontSize: 14.5,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    'Destination : ${bloc.destination}',
                    style: const TextStyle(
                      color: CubiqqColors.textSecondary,
                      fontSize: 12.5,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '${bloc.longueurCm.toStringAsFixed(0)}×'
                    '${bloc.largeurCm.toStringAsFixed(0)}×'
                    '${bloc.hauteurCm.toStringAsFixed(0)} cm  ·  '
                    '${bloc.poidsKg.toStringAsFixed(0)} kg',
                    style: const TextStyle(
                      color: CubiqqColors.textSecondary,
                      fontSize: 12,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Wrap(
                    spacing: 6,
                    runSpacing: 6,
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 5,
                        ),
                        decoration: BoxDecoration(
                          color: _couleurStatut.withValues(alpha: 0.12),
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: Text(
                          bloc.statut.libelle,
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                            color: _couleurStatut,
                          ),
                        ),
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
}
