import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/bloc.dart';
import '../models/mission.dart';
import '../models/tache.dart';
import '../models/trajet.dart';
import '../state/async_value.dart';
import '../state/auth_provider.dart';
import '../state/blocs_provider.dart';
import '../state/camions_provider.dart';
import '../state/employes_provider.dart';
import '../state/missions_provider.dart';
import '../state/taches_provider.dart';
import '../state/trajets_provider.dart';
import '../theme.dart';
import '../widgets/app_top_bar.dart';
import 'trajet_detail_screen.dart';

/// Détail d'une mission (voir docs/phase/phase-6-missions-trajets.md) : employés affectés,
/// statut avec transitions Démarrer/Clôturer, liste des trajets, et la flotte/les blocs
/// **déduits** des tâches de la mission — affichés explicitement (pas seulement calculés en
/// silence côté serveur) pour que la déduction reste lisible par l'utilisateur, voir le
/// retour client sur cette phase. Le contenu reste modifiable à tout moment quel que soit le
/// statut — voir la note dans `api/routers/missions.py`.
class MissionDetailScreen extends StatefulWidget {
  const MissionDetailScreen({super.key, required this.missionId});

  final String missionId;

  @override
  State<MissionDetailScreen> createState() => _MissionDetailScreenState();
}

class _MissionDetailScreenState extends State<MissionDetailScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<EmployesProvider>().charger();
      context.read<TrajetsProvider>().charger();
      context.read<TachesProvider>().charger();
      context.read<CamionsProvider>().charger();
      context.read<BlocsProvider>().charger();
    });
  }

  Future<void> _demarrer() async {
    final erreur = await context.read<MissionsProvider>().demarrer(
      widget.missionId,
    );
    if (!mounted || erreur == null) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(erreur)));
  }

  Future<void> _cloturer() async {
    final erreur = await context.read<MissionsProvider>().cloturer(
      widget.missionId,
    );
    if (!mounted || erreur == null) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(erreur)));
  }

  @override
  Widget build(BuildContext context) {
    final missionsEtat = context.watch<MissionsProvider>().etat;
    final mission = switch (missionsEtat) {
      AsyncDonnees(:final valeur) =>
        valeur.where((m) => m.id == widget.missionId).firstOrNull,
      _ => null,
    };

    if (mission == null) {
      return Scaffold(
        appBar: appTopBar(context, 'Mission'),
        body: const Center(
          child: CircularProgressIndicator(color: CubiqqColors.pink),
        ),
      );
    }

    final employesEtat = context.watch<EmployesProvider>().etat;
    final nomsEmployes = switch (employesEtat) {
      AsyncDonnees(:final valeur) => {for (final e in valeur) e.id!: e.nom},
      _ => <String, String>{},
    };

    final trajetsEtat = context.watch<TrajetsProvider>().etat;
    final trajetsDeLaMission = switch (trajetsEtat) {
      AsyncDonnees(:final valeur) =>
        valeur.where((t) => t.missionId == mission.id).toList(),
      _ => <Trajet>[],
    };
    final idsTrajetsDeLaMission = trajetsDeLaMission.map((t) => t.id).toSet();

    // Flotte et blocs de la mission : jamais déclarés directement (voir
    // docs/phase/phase-6-missions-trajets.md), déduits ici des tâches de ses trajets — la même
    // logique que `api/routers/calculs.py::_deriver_depuis_mission` côté serveur, mais affichée
    // explicitement pour que la déduction reste lisible par l'utilisateur.
    final tachesEtat = context.watch<TachesProvider>().etat;
    final tachesDeLaMission = switch (tachesEtat) {
      AsyncDonnees(:final valeur) =>
        valeur
            .where((t) => idsTrajetsDeLaMission.contains(t.trajetId))
            .toList(),
      _ => <Tache>[],
    };
    final camionIdsDeLaMission = {
      for (final t in tachesDeLaMission) t.camionId,
    };
    final blocIdsDeLaMission = {
      for (final t in tachesDeLaMission) ...t.blocIds,
    };

    final camionsEtat = context.watch<CamionsProvider>().etat;
    final nomsCamions = switch (camionsEtat) {
      AsyncDonnees(:final valeur) => {for (final c in valeur) c.id!: c.nom},
      _ => <String, String>{},
    };

    final blocsEtat = context.watch<BlocsProvider>().etat;
    final blocsParId = switch (blocsEtat) {
      AsyncDonnees(:final valeur) => {for (final b in valeur) b.id!: b},
      _ => <String, Bloc>{},
    };
    final peutEditer =
        context.watch<AuthProvider>().utilisateur?.peutEditer ?? false;

    return Scaffold(
      appBar: appTopBar(context, mission.nom),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 96),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        mission.statut.libelle,
                        style: const TextStyle(
                          fontWeight: FontWeight.w800,
                          fontSize: 15,
                        ),
                      ),
                      if (peutEditer &&
                          mission.statut == StatutMission.planifiee)
                        OutlinedButton(
                          // Le thème global fixe `minimumSize: Size.fromHeight(...)` (largeur
                          // infinie) pour les boutons pleine largeur en bas de formulaire — sans
                          // ce recouvrement local, ce bouton compact dans une Row provoque un
                          // crash de layout réel ("BoxConstraints forces an infinite width"),
                          // reproduit et confirmé début du diagnostic.
                          style: OutlinedButton.styleFrom(
                            minimumSize: const Size(0, 36),
                          ),
                          onPressed: _demarrer,
                          child: const Text('Démarrer'),
                        ),
                      if (peutEditer && mission.statut == StatutMission.enCours)
                        ElevatedButton(
                          style: ElevatedButton.styleFrom(
                            minimumSize: const Size(0, 36),
                          ),
                          onPressed: _cloturer,
                          child: const Text('Clôturer'),
                        ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    mission.employeIds
                        .map((id) => nomsEmployes[id] ?? '…')
                        .join(', '),
                    style: const TextStyle(color: CubiqqColors.textSecondary),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),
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
                    '${mission.valeurTotaleEur.toStringAsFixed(2)} €',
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
          if (mission.avertissementsRessources.isNotEmpty) ...[
            const SizedBox(height: 12),
            Card(
              color: CubiqqColors.warningSoft,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(12),
                side: const BorderSide(color: CubiqqColors.warningBorder),
              ),
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 14,
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    for (final avertissement
                        in mission.avertissementsRessources)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 4),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Icon(
                              Icons.warning_amber_rounded,
                              size: 16,
                              color: CubiqqColors.warning,
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                avertissement,
                                style: const TextStyle(
                                  fontSize: 12.5,
                                  color: CubiqqColors.warning,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                  ],
                ),
              ),
            ),
          ],
          const SizedBox(height: 20),
          const Text(
            'FLOTTE ET BLOCS DÉDUITS DES TÂCHES',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w800,
              color: CubiqqColors.textSecondary,
              letterSpacing: 0.5,
            ),
          ),
          const SizedBox(height: 8),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(
                        Icons.local_shipping_outlined,
                        size: 18,
                        color: CubiqqColors.blueSlate,
                      ),
                      const SizedBox(width: 8),
                      Text(
                        'Camions (${camionIdsDeLaMission.length})',
                        style: const TextStyle(
                          fontWeight: FontWeight.w700,
                          fontSize: 13.5,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Text(
                    camionIdsDeLaMission.isEmpty
                        ? 'Aucun camion tant qu\'aucune tâche n\'en utilise un.'
                        : camionIdsDeLaMission
                              .map((id) => nomsCamions[id] ?? '…')
                              .join(', '),
                    style: const TextStyle(
                      color: CubiqqColors.textSecondary,
                      fontSize: 13,
                    ),
                  ),
                  const SizedBox(height: 14),
                  Row(
                    children: [
                      const Icon(
                        Icons.inventory_2_outlined,
                        size: 18,
                        color: CubiqqColors.blueSlate,
                      ),
                      const SizedBox(width: 8),
                      Text(
                        'Blocs (${blocIdsDeLaMission.length})',
                        style: const TextStyle(
                          fontWeight: FontWeight.w700,
                          fontSize: 13.5,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  if (blocIdsDeLaMission.isEmpty)
                    const Text(
                      'Aucun bloc tant qu\'aucune tâche n\'en concerne un.',
                      style: TextStyle(
                        color: CubiqqColors.textSecondary,
                        fontSize: 13,
                      ),
                    )
                  else
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: blocIdsDeLaMission.map((id) {
                        final bloc = blocsParId[id];
                        final couleur = switch (bloc?.statut) {
                          StatutBloc.enMission => CubiqqColors.pink,
                          StatutBloc.depose => CubiqqColors.blueSlate,
                          _ => CubiqqColors.textSecondary,
                        };
                        return Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 10,
                            vertical: 5,
                          ),
                          decoration: BoxDecoration(
                            color: couleur.withValues(alpha: 0.12),
                            borderRadius: BorderRadius.circular(999),
                          ),
                          child: Text(
                            bloc != null
                                ? '${bloc.identifiant} · ${bloc.statut.libelle}'
                                : '…',
                            style: TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w700,
                              color: couleur,
                            ),
                          ),
                        );
                      }).toList(),
                    ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),
          const Text(
            'TRAJETS',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w800,
              color: CubiqqColors.textSecondary,
              letterSpacing: 0.5,
            ),
          ),
          const SizedBox(height: 8),
          if (trajetsDeLaMission.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 20),
              child: Center(
                child: Text(
                  'Aucun trajet pour le moment.',
                  style: TextStyle(color: CubiqqColors.textSecondary),
                ),
              ),
            )
          else
            for (final trajet in trajetsDeLaMission) ...[
              Card(
                child: ListTile(
                  leading: const Icon(
                    Icons.alt_route_outlined,
                    color: CubiqqColors.blueSlate,
                  ),
                  title: Text(
                    trajet.nom,
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      fontSize: 14.5,
                    ),
                  ),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => Navigator.of(context).push(
                    MaterialPageRoute(
                      builder: (_) => TrajetDetailScreen(trajetId: trajet.id!),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 10),
            ],
        ],
      ),
    );
  }
}
