import 'package:cubiqq/widgets/app_top_bar.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets(
    'l\'icône aide de la barre de titre ouvre le guide et le slider avance jusqu\'à la '
    'fermeture (voir demande client du 2026-08-25)',
    (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Builder(
            builder: (context) => Scaffold(
              appBar: appTopBar(context, 'Écran de test'),
            ),
          ),
        ),
      );

      expect(find.byIcon(Icons.help_outline), findsOneWidget);

      await tester.tap(find.byIcon(Icons.help_outline));
      await tester.pumpAndSettle();

      expect(find.text('Comment utiliser Cubiqq'), findsOneWidget);
      expect(find.text('Bienvenue sur Cubiqq'), findsOneWidget);

      // Parcourt tous les slides jusqu'au dernier via le bouton "Suivant".
      for (var i = 0; i < 5; i++) {
        await tester.tap(find.text('Suivant'));
        await tester.pumpAndSettle();
      }

      expect(find.text('Pour vos collaborateurs sur le terrain'), findsOneWidget);
      expect(find.text('Compris !'), findsOneWidget);

      await tester.tap(find.text('Compris !'));
      await tester.pumpAndSettle();

      expect(find.text('Comment utiliser Cubiqq'), findsNothing);
    },
  );
}
