import 'package:flutter/material.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import 'package:provider/provider.dart';

import '../state/auth_provider.dart';
import '../theme.dart';
import '../utils/lien_connexion.dart';

/// Connexion par scan du QR d'un lien de compte provisionné (voir
/// docs/phase/phase-27-partage-lien-multi-tenant.md) — extrait le jeton du contenu scanné et
/// appelle `/auth/lien/{jeton}` via [AuthProvider.connecterParLien], même comportement
/// (succès/échec, révoqué/expiré) que la saisie manuelle du lien intercepté en deep link (voir
/// `utils/lien_connexion.dart`, partagé entre les deux chemins).
class ScanConnexionScreen extends StatefulWidget {
  const ScanConnexionScreen({super.key});

  @override
  State<ScanConnexionScreen> createState() => _ScanConnexionScreenState();
}

class _ScanConnexionScreenState extends State<ScanConnexionScreen> {
  final _controleur = MobileScannerController();
  bool _traitementEnCours = false;
  String? _erreur;

  @override
  void dispose() {
    _controleur.dispose();
    super.dispose();
  }

  Future<void> _surDetection(BarcodeCapture capture) async {
    if (_traitementEnCours) return;
    final contenu = capture.barcodes.isEmpty
        ? null
        : capture.barcodes.first.rawValue;
    if (contenu == null) return;

    final jeton = extraireJetonDepuisContenuScanne(contenu);
    if (jeton == null) {
      setState(
        () => _erreur = "Ce QR code n'est pas un lien de connexion Cubiqq valide.",
      );
      return;
    }

    setState(() {
      _traitementEnCours = true;
      _erreur = null;
    });
    final erreur = await context.read<AuthProvider>().connecterParLien(jeton);
    if (!mounted) return;
    if (erreur != null) {
      setState(() {
        _traitementEnCours = false;
        _erreur = erreur;
      });
      return;
    }
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Se connecter via QR')),
      body: Stack(
        fit: StackFit.expand,
        children: [
          MobileScanner(
            controller: _controleur,
            onDetect: _surDetection,
            errorBuilder: (context, error) => _EtatErreurCamera(erreur: error),
          ),
          if (_erreur != null)
            Positioned(
              left: 16,
              right: 16,
              bottom: 24,
              child: Material(
                color: CubiqqColors.errorSoft,
                borderRadius: BorderRadius.circular(10),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Text(
                    _erreur!,
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      color: CubiqqColors.error,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ),
            ),
          if (_traitementEnCours)
            const ColoredBox(
              color: Color(0x66000000),
              child: Center(
                child: CircularProgressIndicator(color: CubiqqColors.pink),
              ),
            ),
        ],
      ),
    );
  }
}

class _EtatErreurCamera extends StatelessWidget {
  const _EtatErreurCamera({required this.erreur});

  final MobileScannerException erreur;

  @override
  Widget build(BuildContext context) {
    final message = erreur.errorCode == MobileScannerErrorCode.permissionDenied
        ? "Accès à la caméra refusé — autorisez-le dans les réglages de "
              "l'appareil pour scanner un QR code, ou saisissez le lien reçu "
              'manuellement.'
        : "Impossible d'accéder à la caméra sur cet appareil.";
    return ColoredBox(
      color: CubiqqColors.navy,
      child: Center(
        child: Padding(
          padding: const EdgeInsets.all(28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(
                Icons.no_photography_outlined,
                color: Colors.white,
                size: 40,
              ),
              const SizedBox(height: 14),
              Text(
                message,
                textAlign: TextAlign.center,
                style: const TextStyle(color: Colors.white, fontSize: 13.5),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
