import 'package:flutter/material.dart';

import '../theme.dart';

/// Slide unique du guide d'aide — description volontairement courte, l'icône et le titre
/// portent l'essentiel du message (voir `afficherAide`).
class _SlideAide {
  const _SlideAide({required this.icone, required this.titre, required this.texte});

  final IconData icone;
  final String titre;
  final String texte;
}

const _slides = [
  _SlideAide(
    icone: Icons.rocket_launch_outlined,
    titre: 'Bienvenue sur Cubiqq',
    texte:
        'Cubiqq organise le chargement de vos camions, du dépôt jusqu\'à la tournée — sans '
        'transformer le travail de vos équipes en casse-tête.',
  ),
  _SlideAide(
    icone: Icons.local_shipping_outlined,
    titre: '1. Enregistrez votre flotte',
    texte:
        'Renseignez vos camions dans l\'onglet Camions (gabarit, essieux si besoin) — Cubiqq '
        's\'en sert pour proposer un chargement qui respecte les contraintes réelles du '
        'véhicule.',
  ),
  _SlideAide(
    icone: Icons.inventory_2_outlined,
    titre: '2. Enregistrez vos marchandises',
    texte:
        'Chaque bloc (palette, chariot...) est décrit une fois : dimensions, poids, '
        'destination. Mesurez-le à la caméra si cette option est activée sur votre appareil.',
  ),
  _SlideAide(
    icone: Icons.map_outlined,
    titre: '3. Organisez missions et trajets',
    texte:
        'Groupez les tournées par journée, découpez-les en trajets et en arrêts (dépôt, '
        'récupération) — Cubiqq déduit automatiquement la flotte et les blocs concernés, pas '
        'besoin de tout ressaisir.',
  ),
  _SlideAide(
    icone: Icons.calculate_outlined,
    titre: '4. Laissez Cubiqq calculer le chargement',
    texte:
        'Un calcul propose un plan qui respecte le poids, la fragilité et l\'équilibre du '
        'camion. Ce sont toujours des préférences, jamais des contraintes qui bloquent le '
        'travail de vos équipes.',
  ),
  _SlideAide(
    icone: Icons.groups_outlined,
    titre: 'Pour vos collaborateurs sur le terrain',
    texte:
        'Ils ouvrent la mission du jour et suivent le plan 2D/3D, arrêt par arrêt, avec une '
        'explication pour chaque bloc — pas besoin de comprendre le calcul pour bien remplir '
        'le camion.',
  ),
];

/// Guide d'utilisation accessible à tout moment depuis `appTopBar` — un slider qui déroule le
/// workflow complet, de la configuration (côté logistique/management) jusqu'à l'usage terrain
/// (côté collaborateurs qui chargent les camions), voir demande client du 2026-08-25.
void afficherAide(BuildContext context) {
  showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    backgroundColor: CubiqqColors.surface,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
    ),
    builder: (context) => const _AideContenu(),
  );
}

class _AideContenu extends StatefulWidget {
  const _AideContenu();

  @override
  State<_AideContenu> createState() => _AideContenuState();
}

class _AideContenuState extends State<_AideContenu> {
  final _controleur = PageController();
  int _page = 0;

  @override
  void dispose() {
    _controleur.dispose();
    super.dispose();
  }

  void _suivant() {
    if (_page == _slides.length - 1) {
      Navigator.of(context).pop();
      return;
    }
    _controleur.nextPage(
      duration: const Duration(milliseconds: 250),
      curve: Curves.easeOut,
    );
  }

  @override
  Widget build(BuildContext context) {
    final dernierePage = _page == _slides.length - 1;

    return SafeArea(
      child: SizedBox(
        height: MediaQuery.of(context).size.height * 0.68,
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 14, 8, 0),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Comment utiliser Cubiqq',
                    style: TextStyle(fontWeight: FontWeight.w800, fontSize: 16.5),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close),
                    tooltip: 'Fermer',
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ],
              ),
            ),
            Expanded(
              child: PageView.builder(
                controller: _controleur,
                onPageChanged: (i) => setState(() => _page = i),
                itemCount: _slides.length,
                itemBuilder: (context, i) {
                  final slide = _slides[i];
                  // `SingleChildScrollView` plutôt qu'une simple `Column` centrée : un texte
                  // plus long sur un petit écran (ou une police système agrandie) ne doit
                  // jamais provoquer un dépassement — voir même piège déjà rencontré/corrigé
                  // ailleurs dans l'app (ex. bloc_form_screen.dart).
                  return SingleChildScrollView(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 32,
                      vertical: 12,
                    ),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Container(
                          width: 84,
                          height: 84,
                          decoration: const BoxDecoration(
                            color: CubiqqColors.pinkSoft,
                            shape: BoxShape.circle,
                          ),
                          child: Icon(slide.icone, size: 40, color: CubiqqColors.pink),
                        ),
                        const SizedBox(height: 24),
                        Text(
                          slide.titre,
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                            fontWeight: FontWeight.w800,
                            fontSize: 19,
                          ),
                        ),
                        const SizedBox(height: 12),
                        Text(
                          slide.texte,
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                            color: CubiqqColors.textSecondary,
                            fontSize: 14.5,
                            height: 1.4,
                          ),
                        ),
                      ],
                    ),
                  );
                },
              ),
            ),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: List.generate(
                _slides.length,
                (i) => AnimatedContainer(
                  duration: const Duration(milliseconds: 200),
                  margin: const EdgeInsets.symmetric(horizontal: 3),
                  width: i == _page ? 20 : 6,
                  height: 6,
                  decoration: BoxDecoration(
                    color: i == _page ? CubiqqColors.pink : CubiqqColors.border,
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 16, 20, 20),
              child: ElevatedButton(
                onPressed: _suivant,
                child: Text(dernierePage ? 'Compris !' : 'Suivant'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
