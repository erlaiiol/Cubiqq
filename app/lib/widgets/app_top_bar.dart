import 'package:flutter/material.dart';

import '../screens/parametres_screen.dart';
import 'aide_dialog.dart';

/// Barre de titre partagée par les écrans principaux — icône aide puis icône réglages en haut
/// à droite (voir canvas "Cubiqq Mobile Design"). `actionsSupplementaires` s'insèrent avant ces
/// deux icônes (voir `MissionsScreen`, qui y place les accès Journées/Employés — des écrans
/// secondaires qui suivent le même principe que Paramètres : pas d'onglet dédié). L'icône aide
/// est volontairement sur chaque écran plutôt que dans un seul (demande client du
/// 2026-08-25 : le guide doit rester accessible à tout moment, pas seulement à la connexion).
PreferredSizeWidget appTopBar(
  BuildContext context,
  String titre, {
  List<Widget> actionsSupplementaires = const [],
}) {
  return AppBar(
    title: Text(titre),
    actions: [
      ...actionsSupplementaires,
      IconButton(
        icon: const Icon(Icons.help_outline),
        tooltip: 'Comment utiliser Cubiqq',
        onPressed: () => afficherAide(context),
      ),
      IconButton(
        icon: const Icon(Icons.settings_outlined),
        tooltip: 'Paramètres',
        onPressed: () => Navigator.of(context)
            .push(MaterialPageRoute(builder: (_) => const ParametresScreen())),
      ),
    ],
  );
}
