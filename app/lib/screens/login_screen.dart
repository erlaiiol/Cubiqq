import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/auth_provider.dart';
import '../theme.dart';
import 'scan_connexion_screen.dart';

/// Identifiants du compte de démonstration, injectés par `make demo` via `--dart-define`
/// (voir Makefile) — vides en dev/prod, le bouton de connexion en un clic ne s'affiche donc
/// que pour un build/lancement de démo.
const String _demoEmail = String.fromEnvironment('DEMO_EMAIL');
const String _demoMotDePasse = String.fromEnvironment('DEMO_MOT_DE_PASSE');

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

/// Pas d'inscription libre-service (voir
/// docs/phase/phase-12-securite-fiabilite.md) : un compte responsable logistique donne un
/// accès complet en écriture, seul `scripts/creer_utilisateur.py` en crée.
class _LoginScreenState extends State<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _emailController = TextEditingController();
  final _motDePasseController = TextEditingController();

  bool _enCours = false;
  String? _erreur;

  @override
  void dispose() {
    _emailController.dispose();
    _motDePasseController.dispose();
    super.dispose();
  }

  Future<void> _soumettre() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _enCours = true;
      _erreur = null;
    });

    final erreur = await context.read<AuthProvider>().connecter(
      _emailController.text.trim(),
      _motDePasseController.text,
    );

    if (!mounted) return;
    setState(() {
      _enCours = false;
      _erreur = erreur;
    });
  }

  Future<void> _connexionDemo() async {
    setState(() {
      _enCours = true;
      _erreur = null;
    });
    final erreur = await context.read<AuthProvider>().connecter(
      _demoEmail,
      _demoMotDePasse,
    );
    if (!mounted) return;
    setState(() {
      _enCours = false;
      _erreur = erreur;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 28),
            child: Form(
              key: _formKey,
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Container(
                    width: 64,
                    height: 64,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: CubiqqColors.navy,
                      borderRadius: BorderRadius.circular(18),
                    ),
                    child: const Icon(
                      Icons.local_shipping_rounded,
                      color: Colors.white,
                      size: 32,
                    ),
                  ),
                  const SizedBox(height: 20),
                  Text(
                    'Cubiqq',
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.headlineMedium
                        ?.copyWith(fontWeight: FontWeight.w800),
                  ),
                  const SizedBox(height: 4),
                  const Text(
                    'Planifiez le chargement de vos camions',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: CubiqqColors.textSecondary),
                  ),
                  const SizedBox(height: 32),
                  TextFormField(
                    controller: _emailController,
                    keyboardType: TextInputType.emailAddress,
                    decoration: const InputDecoration(labelText: 'Email'),
                    validator: (v) => (v == null || !v.contains('@'))
                        ? 'Email invalide'
                        : null,
                  ),
                  const SizedBox(height: 14),
                  TextFormField(
                    controller: _motDePasseController,
                    obscureText: true,
                    decoration: const InputDecoration(
                      labelText: 'Mot de passe',
                    ),
                    validator: (v) => (v == null || v.length < 8)
                        ? 'Au moins 8 caractères'
                        : null,
                  ),
                  if (_erreur != null) ...[
                    const SizedBox(height: 14),
                    Text(
                      _erreur!,
                      style: const TextStyle(
                        color: CubiqqColors.error,
                        fontSize: 13,
                      ),
                    ),
                  ],
                  const SizedBox(height: 24),
                  ElevatedButton(
                    onPressed: _enCours ? null : _soumettre,
                    child: _enCours
                        ? const SizedBox(
                            width: 20,
                            height: 20,
                            child: CircularProgressIndicator(
                              color: Colors.white,
                              strokeWidth: 2,
                            ),
                          )
                        : const Text('Se connecter'),
                  ),
                  const SizedBox(height: 10),
                  OutlinedButton.icon(
                    onPressed: _enCours
                        ? null
                        : () => Navigator.of(context).push(
                            MaterialPageRoute(
                              builder: (_) => const ScanConnexionScreen(),
                            ),
                          ),
                    icon: const Icon(
                      Icons.qr_code_scanner,
                      size: 18,
                      color: CubiqqColors.blueSlate,
                    ),
                    label: const Text('Se connecter via QR'),
                  ),
                  if (_demoEmail.isNotEmpty && _demoMotDePasse.isNotEmpty) ...[
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 12),
                      child: Row(
                        children: [
                          Expanded(child: Divider(color: CubiqqColors.border)),
                          Padding(
                            padding: EdgeInsets.symmetric(horizontal: 10),
                            child: Text(
                              'DÉMONSTRATION',
                              style: TextStyle(
                                fontSize: 10.5,
                                fontWeight: FontWeight.w800,
                                color: CubiqqColors.textSecondary,
                                letterSpacing: 0.5,
                              ),
                            ),
                          ),
                          Expanded(child: Divider(color: CubiqqColors.border)),
                        ],
                      ),
                    ),
                    OutlinedButton.icon(
                      onPressed: _enCours ? null : _connexionDemo,
                      icon: const Icon(
                        Icons.bolt_rounded,
                        size: 18,
                        color: CubiqqColors.pink,
                      ),
                      label: const Text('Découvrir avec le compte démo'),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
