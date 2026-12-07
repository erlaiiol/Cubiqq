import 'package:flutter/material.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../theme.dart';

/// QR pointeur affiché sur le mobile de l'employé à la clôture d'un trajet (voir
/// docs/phase/phase-41-capture-terrain-validation-qr.md) — encode uniquement `trajetId`, jamais
/// les données elles-mêmes (observations/incidents/pertes transitent déjà par l'API dès que
/// l'employé retrouve du réseau). Scanné depuis le web manager pour ouvrir directement l'écran
/// « à valider » filtré sur ce trajet. Affichage seulement : aucune lecture QR ici (hors
/// périmètre, voir `mobile_scanner`, réservé au scan du lien de connexion).
class TrajetQrScreen extends StatelessWidget {
  const TrajetQrScreen({super.key, required this.trajetId, this.nomTrajet});

  final String trajetId;
  final String? nomTrajet;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('QR de fin de tournée')),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (nomTrajet != null) ...[
                Text(
                  nomTrajet!,
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 16,
                  ),
                ),
                const SizedBox(height: 16),
              ],
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: QrImageView(
                    data: trajetId,
                    size: 220,
                    backgroundColor: Colors.white,
                  ),
                ),
              ),
              const SizedBox(height: 20),
              const Text(
                "Montrez ce code au responsable au retour à l'entrepôt : il ouvre "
                'directement les signalements en attente pour cette tournée.',
                textAlign: TextAlign.center,
                style: TextStyle(
                  color: CubiqqColors.textSecondary,
                  fontSize: 13,
                  height: 1.4,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
