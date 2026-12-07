import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/employes_provider.dart';
import '../theme.dart';
import '../widgets/app_top_bar.dart';
import '../widgets/network_state_view.dart';

/// Consultation des employés (voir docs/phase/phase-6-missions-trajets.md) — écran secondaire
/// accessible depuis `MissionsScreen`, pas un onglet dédié (même principe que Paramètres).
/// Gestion (créer/modifier/supprimer) retirée en
/// [phase 37](../../docs/phase/phase-37-recentrage-app-mobile-worker.md) — couverte par le web.
class EmployesScreen extends StatefulWidget {
  const EmployesScreen({super.key});

  @override
  State<EmployesScreen> createState() => _EmployesScreenState();
}

class _EmployesScreenState extends State<EmployesScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback(
      (_) => context.read<EmployesProvider>().charger(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<EmployesProvider>();

    return Scaffold(
      appBar: appTopBar(context, 'Employés'),
      body: RefreshIndicator(
        onRefresh: () => provider.charger(),
        child: NetworkStateView(
          valeur: provider.etat,
          onReessayer: provider.charger,
          construireDonnees: (context, employes) {
            if (employes.isEmpty) {
              return ListView(
                children: const [
                  SizedBox(height: 120),
                  Center(
                    child: Text(
                      'Aucun employé pour le moment.',
                      style: TextStyle(color: CubiqqColors.textSecondary),
                    ),
                  ),
                ],
              );
            }
            return ListView.separated(
              padding: const EdgeInsets.fromLTRB(20, 12, 20, 96),
              itemCount: employes.length,
              separatorBuilder: (_, _) => const SizedBox(height: 10),
              itemBuilder: (context, i) => Card(
                child: ListTile(
                  leading: const Icon(
                    Icons.person_outline,
                    color: CubiqqColors.blueSlate,
                  ),
                  title: Text(
                    employes[i].nom,
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      fontSize: 14.5,
                    ),
                  ),
                  subtitle: employes[i].telephone != null
                      ? Text(employes[i].telephone!)
                      : null,
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}
