import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import '../models/journee.dart';
import '../models/mission.dart';
import '../state/async_value.dart';
import '../state/journees_provider.dart';
import '../state/missions_provider.dart';
import '../theme.dart';
import '../widgets/app_top_bar.dart';
import '../widgets/network_state_view.dart';
import 'employes_screen.dart';
import 'journees_screen.dart';
import 'mission_detail_screen.dart';

/// Liste des missions groupées par journée (regroupement fait côté client — voir
/// docs/phase/phase-6-missions-trajets.md, pas de nouvel endpoint serveur pour ça).
class MissionsScreen extends StatefulWidget {
  const MissionsScreen({super.key});

  @override
  State<MissionsScreen> createState() => _MissionsScreenState();
}

class _MissionsScreenState extends State<MissionsScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<MissionsProvider>().charger();
      context.read<JourneesProvider>().charger();
    });
  }

  @override
  Widget build(BuildContext context) {
    final missionsProvider = context.watch<MissionsProvider>();
    final journeesEtat = context.watch<JourneesProvider>().etat;

    final journeesParId = switch (journeesEtat) {
      AsyncDonnees(:final valeur) => {for (final j in valeur) j.id!: j},
      _ => <String, Journee>{},
    };

    return Scaffold(
      appBar: appTopBar(
        context,
        'Missions',
        actionsSupplementaires: [
          IconButton(
            icon: const Icon(Icons.calendar_today_outlined),
            tooltip: 'Journées',
            onPressed: () => Navigator.of(
              context,
            ).push(MaterialPageRoute(builder: (_) => const JourneesScreen())),
          ),
          IconButton(
            icon: const Icon(Icons.people_outline),
            tooltip: 'Employés',
            onPressed: () => Navigator.of(
              context,
            ).push(MaterialPageRoute(builder: (_) => const EmployesScreen())),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () => missionsProvider.charger(),
        child: NetworkStateView(
          valeur: missionsProvider.etat,
          onReessayer: missionsProvider.charger,
          construireDonnees: (context, missions) {
            if (missions.isEmpty) {
              return ListView(
                children: const [
                  SizedBox(height: 120),
                  Center(
                    child: Text(
                      'Aucune mission pour le moment.',
                      style: TextStyle(color: CubiqqColors.textSecondary),
                    ),
                  ),
                ],
              );
            }

            final missionsParJournee = <String, List<Mission>>{};
            for (final mission in missions) {
              missionsParJournee
                  .putIfAbsent(mission.journeeId, () => [])
                  .add(mission);
            }
            final journeeIds = missionsParJournee.keys.toList()
              ..sort((a, b) {
                final dateA = journeesParId[a]?.date;
                final dateB = journeesParId[b]?.date;
                if (dateA == null || dateB == null) return 0;
                return dateA.compareTo(dateB);
              });

            return ListView(
              padding: const EdgeInsets.fromLTRB(20, 12, 20, 96),
              children: [
                for (final journeeId in journeeIds) ...[
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8, top: 8),
                    child: Text(
                      journeesParId[journeeId] != null
                          ? DateFormat(
                              'EEEE d MMMM y',
                              'fr_FR',
                            ).format(journeesParId[journeeId]!.date)
                          : 'Journée inconnue',
                      style: const TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w800,
                        color: CubiqqColors.textSecondary,
                        letterSpacing: 0.5,
                      ),
                    ),
                  ),
                  for (final mission in missionsParJournee[journeeId]!) ...[
                    _MissionRow(mission: mission),
                    const SizedBox(height: 10),
                  ],
                ],
              ],
            );
          },
        ),
      ),
    );
  }
}

class _MissionRow extends StatelessWidget {
  const _MissionRow({required this.mission});

  final Mission mission;

  Color get _couleurStatut => switch (mission.statut) {
    StatutMission.planifiee => CubiqqColors.blueSlate,
    StatutMission.enCours => CubiqqColors.pink,
    StatutMission.terminee => CubiqqColors.textSecondary,
  };

  @override
  Widget build(BuildContext context) {
    return Card(
      child: ListTile(
        onTap: () => Navigator.of(context).push(
          MaterialPageRoute(
            builder: (_) => MissionDetailScreen(missionId: mission.id!),
          ),
        ),
        leading: const Icon(
          Icons.route_outlined,
          color: CubiqqColors.blueSlate,
        ),
        title: Text(
          mission.nom,
          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5),
        ),
        subtitle: Text(
          '${mission.employeIds.length} employé(s)',
          style: const TextStyle(
            color: CubiqqColors.textSecondary,
            fontSize: 12.5,
          ),
        ),
        trailing: Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
          decoration: BoxDecoration(
            color: _couleurStatut.withValues(alpha: 0.12),
            borderRadius: BorderRadius.circular(999),
          ),
          child: Text(
            mission.statut.libelle,
            style: TextStyle(
              fontSize: 11,
              fontWeight: FontWeight.w700,
              color: _couleurStatut,
            ),
          ),
        ),
      ),
    );
  }
}
