import 'package:flutter/material.dart';

import 'blocs_screen.dart';
import 'camions_screen.dart';
import 'missions_screen.dart';
import 'plans_screen.dart';

/// Coquille de navigation principale — onglets fixes en bas (voir canvas "Cubiqq Mobile
/// Design" : Camions / Blocs / Missions / Plans — recentré sur la consultation terrain en
/// [phase 37](../../docs/phase/phase-37-recentrage-app-mobile-worker.md), Produits et Calcul
/// retirés, couverts par le web), Paramètres accessible depuis chaque écran via l'icône
/// réglages en haut à droite plutôt qu'un onglet dédié — Journées et Employés (voir
/// docs/phase/phase-6-missions-trajets.md) suivent le même principe, accessibles depuis
/// l'écran Missions.
class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _index = 0;

  static const _ecrans = [
    CamionsScreen(),
    BlocsScreen(),
    MissionsScreen(),
    PlansScreen(),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: IndexedStack(index: _index, children: _ecrans),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.local_shipping_outlined),
            selectedIcon: Icon(Icons.local_shipping_rounded),
            label: 'Camions',
          ),
          NavigationDestination(
            icon: Icon(Icons.inventory_2_outlined),
            selectedIcon: Icon(Icons.inventory_2_rounded),
            label: 'Blocs',
          ),
          NavigationDestination(
            icon: Icon(Icons.map_outlined),
            selectedIcon: Icon(Icons.map_rounded),
            label: 'Missions',
          ),
          NavigationDestination(
            icon: Icon(Icons.grid_view_outlined),
            selectedIcon: Icon(Icons.grid_view_rounded),
            label: 'Plans',
          ),
        ],
      ),
    );
  }
}
