import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import '../api/api_exception.dart';
import '../api/cubiqq_repository.dart';
import '../models/calcul.dart';
import '../state/async_value.dart';
import '../theme.dart';
import '../widgets/app_top_bar.dart';
import '../widgets/network_state_view.dart';
import 'plan_screen.dart';

/// Historique des calculs (voir docs/phase/phase-5-application-mobile.md : la table
/// `calculs`, horodatée, sert elle-même d'historique — pas de table dédiée séparée).
class PlansScreen extends StatefulWidget {
  const PlansScreen({super.key});

  @override
  State<PlansScreen> createState() => _PlansScreenState();
}

class _PlansScreenState extends State<PlansScreen> {
  AsyncValue<List<Calcul>> _etat = const AsyncInactif();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _charger());
  }

  Future<void> _charger() async {
    setState(() => _etat = const AsyncChargement());
    try {
      final calculs = await context.read<CubiqqRepository>().listerCalculs();
      if (!mounted) return;
      setState(() => _etat = AsyncDonnees(calculs));
    } on ApiException catch (e) {
      if (mounted) setState(() => _etat = AsyncErreur(e.message));
    } on ErreurReseau catch (e) {
      if (mounted) setState(() => _etat = AsyncErreur(e.message));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: appTopBar(context, 'Plans'),
      body: RefreshIndicator(
        onRefresh: _charger,
        child: NetworkStateView(
          valeur: _etat,
          onReessayer: _charger,
          construireDonnees: (context, calculs) {
            if (calculs.isEmpty) {
              return ListView(
                children: const [
                  SizedBox(height: 120),
                  Center(
                    child: Text(
                      'Aucun calcul pour le moment.',
                      style: TextStyle(color: CubiqqColors.textSecondary),
                    ),
                  ),
                ],
              );
            }
            final tries = [...calculs]
              ..sort((a, b) => b.creeLe.compareTo(a.creeLe));
            return ListView.separated(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
              itemCount: tries.length,
              separatorBuilder: (_, _) => const SizedBox(height: 10),
              itemBuilder: (context, i) => _CalculCard(calcul: tries[i]),
            );
          },
        ),
      ),
    );
  }
}

class _CalculCard extends StatelessWidget {
  const _CalculCard({required this.calcul});

  final Calcul calcul;

  @override
  Widget build(BuildContext context) {
    final succes = calcul.statut == StatutCalcul.succes;
    final nbCamions = calcul.resultat.camionsUtilises.length;
    final nbBlocs = calcul.resultat.affectation.length;

    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(18),
        onTap: nbCamions == 0
            ? null
            : () => Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => PlanScreen(calcul: calcul)),
              ),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            children: [
              Container(
                width: 42,
                height: 42,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: succes
                      ? CubiqqColors.pinkSoft
                      : CubiqqColors.errorSoft,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Icon(
                  succes ? Icons.check_rounded : Icons.priority_high_rounded,
                  color: succes ? CubiqqColors.pink : CubiqqColors.error,
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      DateFormat(
                        'd MMM y · HH:mm',
                        'fr_FR',
                      ).format(calcul.creeLe),
                      style: const TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 14,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      '$nbBlocs bloc(s) · $nbCamions camion(s)',
                      style: const TextStyle(
                        color: CubiqqColors.textSecondary,
                        fontSize: 12.5,
                      ),
                    ),
                  ],
                ),
              ),
              const Icon(
                Icons.chevron_right_rounded,
                color: CubiqqColors.textSecondary,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
