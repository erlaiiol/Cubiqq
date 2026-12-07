import 'package:flutter/material.dart';

import '../state/async_value.dart';
import '../theme.dart';

/// Rendu uniforme d'un [AsyncValue] : jamais d'écran blanc silencieux (voir
/// development-rules.md). Un seul endroit décide de l'apparence de chaque état réseau.
class NetworkStateView<T> extends StatelessWidget {
  const NetworkStateView({
    super.key,
    required this.valeur,
    required this.construireDonnees,
    this.onReessayer,
    this.messageInactif,
  });

  final AsyncValue<T> valeur;
  final Widget Function(BuildContext context, T donnees) construireDonnees;
  final VoidCallback? onReessayer;
  final String? messageInactif;

  @override
  Widget build(BuildContext context) {
    return switch (valeur) {
      AsyncInactif() => _EtatVide(message: messageInactif ?? ''),
      AsyncChargement() => const Center(
        child: Padding(
          padding: EdgeInsets.all(32),
          child: CircularProgressIndicator(color: CubiqqColors.pink),
        ),
      ),
      AsyncErreur(:final message) => _EtatErreur(
        message: message,
        onReessayer: onReessayer,
      ),
      AsyncDonnees(:final valeur) => construireDonnees(context, valeur),
    };
  }
}

class _EtatErreur extends StatelessWidget {
  const _EtatErreur({required this.message, this.onReessayer});

  final String message;
  final VoidCallback? onReessayer;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(
              Icons.wifi_off_rounded,
              color: CubiqqColors.error,
              size: 40,
            ),
            const SizedBox(height: 12),
            Text(
              message,
              textAlign: TextAlign.center,
              style: const TextStyle(
                color: CubiqqColors.textSecondary,
                fontSize: 14,
              ),
            ),
            if (onReessayer != null) ...[
              const SizedBox(height: 16),
              OutlinedButton(
                onPressed: onReessayer,
                child: const Text('Réessayer'),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _EtatVide extends StatelessWidget {
  const _EtatVide({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    if (message.isEmpty) return const SizedBox.shrink();
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Text(
          message,
          textAlign: TextAlign.center,
          style: const TextStyle(
            color: CubiqqColors.textSecondary,
            fontSize: 14,
          ),
        ),
      ),
    );
  }
}
