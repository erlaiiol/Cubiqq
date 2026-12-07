import 'package:flutter/material.dart';

import '../theme.dart';

/// Carte d'alerte — couleur ambre (avertissement) volontairement distincte du rose de marque
/// (voir engine/rendering.py `formater_alertes` et docs/phase/phase-5-application-mobile.md).
class AlertCard extends StatelessWidget {
  const AlertCard({super.key, required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      decoration: BoxDecoration(
        color: CubiqqColors.warningSoft,
        border: Border.all(color: CubiqqColors.warningBorder),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(
            Icons.warning_amber_rounded,
            color: CubiqqColors.warning,
            size: 18,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              message,
              style: const TextStyle(
                color: Color(0xFF7A5316),
                fontSize: 12.5,
                height: 1.4,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
