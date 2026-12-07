import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import '../models/journee.dart';
import '../state/journees_provider.dart';
import '../theme.dart';
import '../widgets/app_top_bar.dart';
import '../widgets/network_state_view.dart';

/// Calendrier de consultation (voir docs/phase/phase-37-recentrage-app-mobile-worker.md) —
/// écran secondaire accessible depuis `MissionsScreen`, pas un onglet dédié (même principe que
/// Paramètres). Gestion (créer/modifier/supprimer/corbeille) retirée à cette même phase,
/// couverte par le web.
class JourneesScreen extends StatefulWidget {
  const JourneesScreen({super.key});

  @override
  State<JourneesScreen> createState() => _JourneesScreenState();
}

class _JourneesScreenState extends State<JourneesScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback(
      (_) => context.read<JourneesProvider>().charger(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<JourneesProvider>();

    return Scaffold(
      appBar: appTopBar(context, 'Journées'),
      body: RefreshIndicator(
        onRefresh: () => provider.charger(),
        child: NetworkStateView(
          valeur: provider.etat,
          onReessayer: provider.charger,
          construireDonnees: (context, journees) {
            if (journees.isEmpty) {
              return ListView(
                children: const [
                  SizedBox(height: 120),
                  Center(
                    child: Text(
                      'Aucune journée pour le moment.',
                      style: TextStyle(color: CubiqqColors.textSecondary),
                    ),
                  ),
                ],
              );
            }
            return ListView.separated(
              padding: const EdgeInsets.fromLTRB(20, 12, 20, 96),
              itemCount: journees.length,
              separatorBuilder: (_, _) => const SizedBox(height: 10),
              itemBuilder: (context, i) => _JourneeRow(journee: journees[i]),
            );
          },
        ),
      ),
    );
  }
}

class _JourneeRow extends StatelessWidget {
  const _JourneeRow({required this.journee});

  final Journee journee;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: ListTile(
        leading: const Icon(
          Icons.calendar_today_outlined,
          color: CubiqqColors.blueSlate,
        ),
        title: Text(
          DateFormat('EEEE d MMMM y', 'fr_FR').format(journee.date),
          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5),
        ),
      ),
    );
  }
}
