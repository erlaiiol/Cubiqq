import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/auth_provider.dart';
import '../theme.dart';

/// Réglages, dont la marge de sécurité personnalisable (voir
/// docs/phase/phase-1-modele-donnees.md et docs/phase/phase-5-application-mobile.md) —
/// `null` = valeurs par défaut du moteur.
class ParametresScreen extends StatefulWidget {
  const ParametresScreen({super.key});

  @override
  State<ParametresScreen> createState() => _ParametresScreenState();
}

class _ParametresScreenState extends State<ParametresScreen> {
  static const _margeCmDefautMoteur = 2.0;
  static const _margeVolumeDefautMoteur = 0.97;

  late double _margeCm;
  late double _margeVolumeRatio;
  bool _personnalise = false;
  bool _enregistrement = false;

  @override
  void initState() {
    super.initState();
    final u = context.read<AuthProvider>().utilisateur;
    _personnalise = u?.margeCm != null || u?.margeVolumeRatio != null;
    _margeCm = u?.margeCm ?? _margeCmDefautMoteur;
    _margeVolumeRatio = u?.margeVolumeRatio ?? _margeVolumeDefautMoteur;
  }

  Future<void> _enregistrer({bool reinitialiser = false}) async {
    setState(() => _enregistrement = true);
    await context.read<AuthProvider>().modifierPreferences(
      margeCm: reinitialiser ? null : _margeCm,
      margeVolumeRatio: reinitialiser ? null : _margeVolumeRatio,
    );
    if (!mounted) return;
    setState(() {
      _enregistrement = false;
      if (reinitialiser) {
        _personnalise = false;
        _margeCm = _margeCmDefautMoteur;
        _margeVolumeRatio = _margeVolumeDefautMoteur;
      }
    });
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Préférences enregistrées.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final utilisateur = context.watch<AuthProvider>().utilisateur;

    return Scaffold(
      appBar: AppBar(title: const Text('Paramètres')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const Text(
            'MARGE DE SÉCURITÉ',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w800,
              color: CubiqqColors.textSecondary,
              letterSpacing: 0.5,
            ),
          ),
          const SizedBox(height: 6),
          const Text(
            "Réduit légèrement la capacité utilisable des camions pour absorber l'écart "
            'entre les dimensions théoriques et la réalité du terrain.',
            style: TextStyle(
              color: CubiqqColors.textSecondary,
              fontSize: 12.5,
              height: 1.4,
            ),
          ),
          const SizedBox(height: 16),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('Personnaliser'),
            subtitle: const Text(
              'Sinon, les valeurs par défaut du moteur sont utilisées.',
            ),
            value: _personnalise,
            activeThumbColor: CubiqqColors.pink,
            onChanged: _enregistrement
                ? null
                : (v) {
                    setState(() => _personnalise = v);
                    if (!v) _enregistrer(reinitialiser: true);
                  },
          ),
          if (_personnalise) ...[
            Card(
              margin: const EdgeInsets.only(top: 8),
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  children: [
                    _champMarge(
                      label: 'Marge sur les dimensions',
                      valeur: _margeCm,
                      unite: 'cm',
                      min: 0,
                      max: 10,
                      onChanged: (v) => setState(() => _margeCm = v),
                    ),
                    const Divider(height: 28),
                    _champMarge(
                      label: 'Marge sur le volume',
                      valeur: (1 - _margeVolumeRatio) * 100,
                      unite: '%',
                      min: 0,
                      max: 15,
                      onChanged: (v) =>
                          setState(() => _margeVolumeRatio = 1 - (v / 100)),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            ElevatedButton(
              onPressed: _enregistrement ? null : () => _enregistrer(),
              child: _enregistrement
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(
                        color: Colors.white,
                        strokeWidth: 2,
                      ),
                    )
                  : const Text('Enregistrer'),
            ),
          ],
          const SizedBox(height: 32),
          const Text(
            'COMPTE',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w800,
              color: CubiqqColors.textSecondary,
              letterSpacing: 0.5,
            ),
          ),
          const SizedBox(height: 8),
          Card(
            child: Column(
              children: [
                ListTile(
                  title: const Text('Email'),
                  trailing: Text(utilisateur?.email ?? ''),
                ),
                const Divider(height: 1),
                ListTile(
                  title: const Text('Rôle'),
                  trailing: Text(
                    utilisateur?.peutEditer == true
                        ? 'Responsable logistique'
                        : 'Employé',
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          OutlinedButton(
            onPressed: () => context.read<AuthProvider>().deconnecter(),
            child: const Text('Se déconnecter'),
          ),
        ],
      ),
    );
  }

  Widget _champMarge({
    required String label,
    required double valeur,
    required String unite,
    required double min,
    required double max,
    required ValueChanged<double> onChanged,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(
              label,
              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
            ),
            Text(
              '${valeur.toStringAsFixed(1)} $unite',
              style: const TextStyle(
                color: CubiqqColors.pink,
                fontWeight: FontWeight.w800,
                fontSize: 14,
              ),
            ),
          ],
        ),
        Slider(
          value: valeur.clamp(min, max),
          min: min,
          max: max,
          activeColor: CubiqqColors.pink,
          onChanged: onChanged,
        ),
      ],
    );
  }
}
