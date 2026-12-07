import 'package:cubiqq/utils/lien_connexion.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('extraireJetonDepuisLien', () {
    test('extrait le jeton d\'un lien cubiqq://lien/<jeton> valide', () {
      expect(
        extraireJetonDepuisLien(Uri.parse('cubiqq://lien/abc123')),
        'abc123',
      );
    });

    test('renvoie null pour un autre schéma', () {
      expect(
        extraireJetonDepuisLien(Uri.parse('https://lien/abc123')),
        isNull,
      );
    });

    test('renvoie null pour un autre hôte', () {
      expect(
        extraireJetonDepuisLien(Uri.parse('cubiqq://autre-chose/abc123')),
        isNull,
      );
    });

    test('renvoie null quand le jeton est absent', () {
      expect(extraireJetonDepuisLien(Uri.parse('cubiqq://lien/')), isNull);
      expect(extraireJetonDepuisLien(Uri.parse('cubiqq://lien')), isNull);
    });
  });

  group('extraireJetonDepuisContenuScanne', () {
    test('extrait le jeton depuis le contenu texte d\'un QR valide', () {
      expect(
        extraireJetonDepuisContenuScanne('cubiqq://lien/jeton-genere'),
        'jeton-genere',
      );
    });

    test('renvoie null pour un contenu qui n\'est pas un lien Cubiqq', () {
      expect(
        extraireJetonDepuisContenuScanne('https://exemple.fr/autre'),
        isNull,
      );
    });

    test('renvoie null pour un contenu scanné qui n\'est pas une URI', () {
      expect(extraireJetonDepuisContenuScanne('pas du tout un lien'), isNull);
    });

    test('renvoie null pour un contenu vide', () {
      expect(extraireJetonDepuisContenuScanne(''), isNull);
    });
  });
}
