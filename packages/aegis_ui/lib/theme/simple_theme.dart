import 'package:flutter/material.dart';
import 'tokens.dart';

/// Design tokens and typography for AegisRecover Simple Mode (v3 specification).
/// Preserves Light, Dark, and High-Contrast palettes and Material 3 ThemeData builders.
class SimpleTheme {
  // ── Light Theme Palette (Default v3) ────────────────────────────────────────
  static const Color backgroundLight = AegisTokens.lightBackground;
  static const Color surfaceLight = AegisTokens.lightSurface;
  static const Color borderLight = AegisTokens.lightBorder;
  static const Color dividerLight = AegisTokens.lightDivider;
  static const Color textPrimaryLight = AegisTokens.lightText;
  static const Color textMutedLight = AegisTokens.lightMuted;
  static const Color primaryLight = AegisTokens.lightPrimary;
  static const Color primaryHoverLight = AegisTokens.lightPrimaryHover;
  static const Color primaryTintLight = AegisTokens.lightPrimaryTint;
  static const Color selectedRowLight = AegisTokens.lightSelectedRow;
  static const Color trackLight = AegisTokens.lightTrack;

  // Status Colors (Light)
  static const Color successLight = AegisTokens.lightSuccess;
  static const Color successTintLight = AegisTokens.lightSuccessTint;
  static const Color warningLight = AegisTokens.lightWarningText;
  static const Color warningTintLight = AegisTokens.lightWarningTint;
  static const Color neutralChipTextLight = AegisTokens.lightNeutralChipText;
  static const Color neutralChipTintLight = AegisTokens.lightNeutralChipTint;
  static const Color dangerLight = AegisTokens.lightDanger;
  static const Color neutralLostLight = AegisTokens.lightMuted;
  static const Color thumbnailPlaceholderLight = AegisTokens.lightTrack;

  // Brand Color (Single-colour Cut A mark)
  static const Color brandNavy = AegisTokens.brandNavy;

  // ── Splash Screen Tokens ────────────────────────────────────────────────────
  static const Color splashBackground = Color(0xFF0F1F33);
  static const Color splashSubtitle = Color(0xFF9FB0C6);
  static const Color splashRingTrack = Color(0x2EFFFFFF); // 18% opacity
  static const Color splashProgressArc = Color(0xFF2F7DE1);
  static const Color splashBarTrack = Color(0x40FFFFFF); // 25% opacity

  // ── Dark Theme Palette (v3 Dark Tokens) ─────────────────────────────────────
  static const Color backgroundDark = Color(0xFF12161C);
  static const Color surfaceDark = Color(0xFF171C24);
  static const Color borderDark = Color(0xFF2A313C);
  static const Color dividerDark = Color(0xFF222832);
  static const Color textPrimaryDark = Color(0xFFE6EAF0);
  static const Color textMutedDark = Color(0xFF9AA6B5);
  static const Color primaryDark = Color(0xFF4C8DF0);
  static const Color primaryHoverDark = Color(0xFF6BA1F3);
  static const Color primaryTintDark = Color(0xFF1E2D45);
  static const Color selectedRowDark = Color(0xFF223049);
  static const Color trackDark = Color(0xFF2A313C);

  // Status Colors (Dark)
  static const Color successDark = Color(0xFF3FBF7F);
  static const Color successTintDark = Color(0x1A3FBF7F);
  static const Color warningDark = Color(0xFFE0A240);
  static const Color warningTintDark = Color(0x1AE0A240);
  static const Color dangerDark = Color(0xFFF0746B);
  static const Color neutralLostDark = Color(0xFF9AA6B5);
  static const Color thumbnailPlaceholderDark = Color(0xFF1E2530);

  // ── Radii & Metrics ─────────────────────────────────────────────────────────
  static const double radiusButton = AegisTokens.radiusButton;
  static const double radiusInput = AegisTokens.radiusInput;
  static const double radiusCard = AegisTokens.radiusCard;
  static const double radiusChip = AegisTokens.radiusChip;
  static const double radiusIconTile = AegisTokens.radiusIconTile;
  static const double radiusThumbnail = AegisTokens.radiusThumbnail;
  static const double borderWidth = AegisTokens.borderWidth;
  static const double selectedBorderWidth = AegisTokens.selectedBorderWidth;

  // ── Typography ──────────────────────────────────────────────────────────────
  static const String fontFamily = AegisTokens.uiFontFamily;
  static const List<String> fontFallbacks = AegisTokens.uiFontFallbacks;

  static TextStyle pageTitle(BuildContext context, {bool isDark = false}) =>
      TextStyle(
        fontFamily: fontFamily,
        fontFamilyFallback: fontFallbacks,
        fontSize: 30,
        fontWeight: FontWeight.w600,
        color: isDark ? textPrimaryDark : textPrimaryLight,
        height: 1.2,
        letterSpacing: -0.4,
      );

  static TextStyle sectionHeader(BuildContext context, {bool isDark = false}) =>
      TextStyle(
        fontFamily: fontFamily,
        fontFamilyFallback: fontFallbacks,
        fontSize: 16,
        fontWeight: FontWeight.w600,
        color: isDark ? textPrimaryDark : textPrimaryLight,
        height: 1.3,
      );

  static TextStyle body(
    BuildContext context, {
    bool isDark = false,
    FontWeight weight = FontWeight.w400,
  }) =>
      TextStyle(
        fontFamily: fontFamily,
        fontFamilyFallback: fontFallbacks,
        fontSize: 14,
        fontWeight: weight,
        color: isDark ? textPrimaryDark : textPrimaryLight,
        height: 1.4,
      );

  static TextStyle bodyMuted(BuildContext context, {bool isDark = false}) =>
      TextStyle(
        fontFamily: fontFamily,
        fontFamilyFallback: fontFallbacks,
        fontSize: 14,
        fontWeight: FontWeight.w400,
        color: isDark ? textMutedDark : textMutedLight,
        height: 1.4,
      );

  static TextStyle caption(BuildContext context, {bool isDark = false}) =>
      TextStyle(
        fontFamily: fontFamily,
        fontFamilyFallback: fontFallbacks,
        fontSize: 12.5,
        fontWeight: FontWeight.w400,
        color: isDark ? textMutedDark : textMutedLight,
        height: 1.35,
      );

  static TextStyle chipLabel({
    Color? color,
    FontWeight weight = FontWeight.w600,
  }) =>
      TextStyle(
        fontFamily: fontFamily,
        fontFamilyFallback: fontFallbacks,
        fontSize: 11,
        fontWeight: weight,
        color: color ?? neutralChipTextLight,
        height: 1.1,
      );

  static TextStyle tabularFigures({
    double fontSize = 14,
    FontWeight weight = FontWeight.w400,
    Color? color,
  }) =>
      TextStyle(
        fontFamily: fontFamily,
        fontFamilyFallback: fontFallbacks,
        fontSize: fontSize,
        fontWeight: weight,
        color: color,
        fontFeatures: const [FontFeature.tabularFigures()],
      );

  // ── Flutter ThemeData Constructors ──────────────────────────────────────────
  static ThemeData get lightTheme {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.light,
      scaffoldBackgroundColor: backgroundLight,
      colorScheme: const ColorScheme.light(
        surface: surfaceLight,
        primary: primaryLight,
        onPrimary: Colors.white,
        onSurface: textPrimaryLight,
        outline: borderLight,
        error: dangerLight,
      ),
      fontFamily: fontFamily,
      fontFamilyFallback: fontFallbacks,
      cardTheme: CardThemeData(
        color: surfaceLight,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          side: const BorderSide(color: borderLight, width: borderWidth),
          borderRadius: BorderRadius.circular(radiusCard),
        ),
      ),
      dividerTheme: const DividerThemeData(
        color: dividerLight,
        thickness: borderWidth,
        space: 1,
      ),
    );
  }

  static ThemeData get darkTheme {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      scaffoldBackgroundColor: backgroundDark,
      colorScheme: const ColorScheme.dark(
        surface: surfaceDark,
        primary: primaryDark,
        onPrimary: Color(0xFF12161C),
        onSurface: textPrimaryDark,
        outline: borderDark,
        error: dangerDark,
      ),
      fontFamily: fontFamily,
      fontFamilyFallback: fontFallbacks,
      cardTheme: CardThemeData(
        color: surfaceDark,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          side: const BorderSide(color: borderDark, width: borderWidth),
          borderRadius: BorderRadius.circular(radiusCard),
        ),
      ),
      dividerTheme: const DividerThemeData(
        color: dividerDark,
        thickness: borderWidth,
        space: 1,
      ),
    );
  }

  // ── High-Contrast Theme Palette ─────────────────────────────────────────────
  static const Color backgroundHC = Color(0xFF000000);
  static const Color surfaceHC = Color(0xFF0A0A0A);
  static const Color borderHC = Color(0xFFFFFFFF);
  static const Color textPrimaryHC = Color(0xFFFFFFFF);
  static const Color textMutedHC = Color(0xFFCCCCCC);
  static const Color primaryHC = Color(0xFF7EC8FF);
  static const Color successHC = Color(0xFF6EE7A0);
  static const Color warningHC = Color(0xFFFFD580);
  static const Color dangerHC = Color(0xFFFF8A80);

  /// True when the active ThemeData uses the Simple Mode High-Contrast palette.
  static bool isHighContrast(BuildContext context) =>
      Theme.of(context).colorScheme.outline == borderHC;

  static ThemeData get highContrastTheme {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      scaffoldBackgroundColor: backgroundHC,
      colorScheme: const ColorScheme.dark(
        surface: surfaceHC,
        primary: primaryHC,
        onPrimary: Color(0xFF000000),
        onSurface: textPrimaryHC,
        outline: borderHC,
        error: dangerHC,
      ),
      fontFamily: fontFamily,
      fontFamilyFallback: fontFallbacks,
      cardTheme: CardThemeData(
        color: surfaceHC,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          side: const BorderSide(color: borderHC, width: 2.0),
          borderRadius: BorderRadius.circular(radiusCard),
        ),
      ),
      dividerTheme: const DividerThemeData(
        color: borderHC,
        thickness: 2.0,
        space: 2,
      ),
    );
  }
}
