// Jetons de design repris du canvas de référence ("Cubiqq Mobile Design") : palette
// rose-gris-bleu, navy/gris dominants pour le contraste terrain, rose corail réservé aux
// actions principales et aux confirmations de succès. Rouge/ambre gardés à part pour les
// alertes — jamais confondus avec la marque (voir docs/phase/phase-5-application-mobile.md).
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class CubiqqColors {
  CubiqqColors._();

  static const bg = Color(0xFFF3F4F7);
  static const surface = Color(0xFFFFFFFF);
  static const border = Color(0xFFE3E6EC);
  static const textPrimary = Color(0xFF1B2436);
  static const textSecondary = Color(0xFF6B7386);
  static const navy = Color(0xFF26324A);
  static const blueSlate = Color(0xFF5C6F94);
  static const pink = Color(0xFFE8637D);
  static const pinkSoft = Color(0xFFFDE7EC);
  static const pinkSoftBorder = Color(0xFFF6C9D3);
  static const error = Color(0xFFD64545);
  static const errorSoft = Color(0xFFFBEAEA);
  static const warning = Color(0xFFC97A1F);
  static const warningSoft = Color(0xFFFBEEDD);
  static const warningBorder = Color(0xFFF0D6AE);

  /// Palette qualitative pour les empreintes de blocs dans les vues de plan — distincte des
  /// couleurs de marque/alerte pour ne jamais s'y confondre (voir engine/rendering.py).
  static const blocFallback = [
    Color(0xFF8FA6C9),
    Color(0xFFC9A0B1),
    Color(0xFF9FBFAE),
    Color(0xFFD9B98A),
    Color(0xFFA79FC9),
  ];
}

ThemeData buildCubiqqTheme() {
  final base = ThemeData(
    useMaterial3: true,
    scaffoldBackgroundColor: CubiqqColors.bg,
    colorScheme: ColorScheme.fromSeed(
      seedColor: CubiqqColors.navy,
      primary: CubiqqColors.navy,
      secondary: CubiqqColors.pink,
      error: CubiqqColors.error,
      surface: CubiqqColors.surface,
    ),
    textTheme: GoogleFonts.manropeTextTheme().apply(
      bodyColor: CubiqqColors.textPrimary,
      displayColor: CubiqqColors.textPrimary,
    ),
  );

  return base.copyWith(
    appBarTheme: AppBarTheme(
      backgroundColor: CubiqqColors.bg,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      foregroundColor: CubiqqColors.textPrimary,
      titleTextStyle: GoogleFonts.manrope(
        fontSize: 22,
        fontWeight: FontWeight.w800,
        color: CubiqqColors.textPrimary,
        letterSpacing: -0.3,
      ),
    ),
    cardTheme: CardThemeData(
      color: CubiqqColors.surface,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(18),
        side: const BorderSide(color: CubiqqColors.border),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: CubiqqColors.surface,
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: CubiqqColors.border),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: CubiqqColors.border),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: CubiqqColors.pink, width: 1.5),
      ),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        backgroundColor: CubiqqColors.pink,
        foregroundColor: Colors.white,
        minimumSize: const Size.fromHeight(52),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        textStyle: GoogleFonts.manrope(
          fontSize: 15.5,
          fontWeight: FontWeight.w700,
        ),
        elevation: 0,
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: CubiqqColors.navy,
        minimumSize: const Size.fromHeight(50),
        side: const BorderSide(color: CubiqqColors.border, width: 1.5),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        textStyle: GoogleFonts.manrope(
          fontSize: 14.5,
          fontWeight: FontWeight.w700,
        ),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: CubiqqColors.surface,
      indicatorColor: CubiqqColors.pinkSoft,
      labelTextStyle: WidgetStateProperty.resolveWith((states) {
        final selected = states.contains(WidgetState.selected);
        return GoogleFonts.manrope(
          fontSize: 11,
          fontWeight: FontWeight.w700,
          color: selected ? CubiqqColors.pink : CubiqqColors.textSecondary,
        );
      }),
      iconTheme: WidgetStateProperty.resolveWith((states) {
        final selected = states.contains(WidgetState.selected);
        return IconThemeData(
          color: selected ? CubiqqColors.pink : CubiqqColors.textSecondary,
        );
      }),
    ),
  );
}
