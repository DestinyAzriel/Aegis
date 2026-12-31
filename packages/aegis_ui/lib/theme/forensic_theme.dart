import 'package:flutter/material.dart';
import 'tokens.dart';

/// Professional / Forensic Mode theme and typography helpers.
/// Defaults to dark theme with compact density (`13 px` UI, bundled monospace
/// for hashes, offsets, paths, and hex).
class ForensicTheme {
  ForensicTheme._();

  // ── Default Dark Tokens (Visual Spec) ───────────────────────────────────────
  static const Color background = Color(0xFF12161C);
  static const Color panel = Color(0xFF171C24);
  static const Color surface = panel;
  static const Color border = Color(0xFF2A313C);
  static const Color textPrimary = Color(0xFFE6EAF0);
  static const Color textSecondary = Color(0xFF9AA6B5);
  static const Color textMuted = textSecondary;
  static const Color primary = Color(0xFF4C8DF0);
  static const Color onPrimary = Color(0xFF12161C);
  static const Color success = Color(0xFF3FBF7F);
  static const Color warning = Color(0xFFE0A240);
  static const Color danger = Color(0xFFF0746B);
  static const Color accent = danger;
  static const Color error = danger;
  static const Color selectedRow = Color(0xFF223049);

  /// Compact UI text style (13 px).
  static TextStyle uiText(
    AegisColorTokens tokens, {
    double fontSize = 13,
    FontWeight fontWeight = FontWeight.w400,
    Color? color,
  }) =>
      TextStyle(
        fontFamily: AegisTokens.uiFontFamily,
        fontFamilyFallback: AegisTokens.uiFontFallbacks,
        fontSize: fontSize,
        fontWeight: fontWeight,
        color: color ?? tokens.textPrimary,
        height: 1.35,
      );

  /// Technical monospace style for hashes, offsets, paths, and hex dumps.
  static TextStyle monoText(
    AegisColorTokens tokens, {
    double fontSize = 12,
    FontWeight fontWeight = FontWeight.w400,
    Color? color,
  }) =>
      TextStyle(
        fontFamily: AegisTokens.monoFontFamily,
        fontFamilyFallback: AegisTokens.monoFontFallbacks,
        fontSize: fontSize,
        fontWeight: fontWeight,
        color: color ?? tokens.textPrimary,
        fontFeatures: const [FontFeature.tabularFigures()],
        height: 1.4,
      );

  static ThemeData buildTheme(
    AegisThemeVariant variant, {
    AegisDensity density = AegisDensity.compact,
  }) {
    final tokens = AegisTokens.professionalTokens(variant);
    final isDark = variant != AegisThemeVariant.light;
    final isHc = variant == AegisThemeVariant.highContrast;
    final borderW = isHc ? 2.0 : 1.0;

    return ThemeData(
      useMaterial3: true,
      brightness: isDark ? Brightness.dark : Brightness.light,
      visualDensity: density == AegisDensity.compact
          ? VisualDensity.compact
          : VisualDensity.standard,
      scaffoldBackgroundColor: tokens.background,
      primaryColor: tokens.primary,
      colorScheme: isDark
          ? ColorScheme.dark(
              surface: tokens.panel,
              primary: tokens.primary,
              onPrimary: tokens.onPrimary,
              onSurface: tokens.textPrimary,
              outline: tokens.border,
              error: tokens.danger,
            )
          : ColorScheme.light(
              surface: tokens.panel,
              primary: tokens.primary,
              onPrimary: tokens.onPrimary,
              onSurface: tokens.textPrimary,
              outline: tokens.border,
              error: tokens.danger,
            ),
      fontFamily: AegisTokens.uiFontFamily,
      fontFamilyFallback: AegisTokens.uiFontFallbacks,
      textTheme: TextTheme(
        displayLarge: uiText(tokens, fontSize: 22, fontWeight: FontWeight.w600),
        headlineMedium: uiText(tokens, fontSize: 16, fontWeight: FontWeight.w600),
        titleLarge: uiText(tokens, fontSize: 14, fontWeight: FontWeight.w600),
        bodyLarge: uiText(tokens, fontSize: 13),
        bodyMedium: uiText(tokens, fontSize: 12, color: tokens.textMuted),
        labelLarge: monoText(tokens, fontSize: 12, fontWeight: FontWeight.w600),
      ),
      cardTheme: CardThemeData(
        color: tokens.panel,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          side: BorderSide(color: tokens.border, width: borderW),
          borderRadius: BorderRadius.circular(AegisTokens.radiusCard),
        ),
      ),
      dividerTheme: DividerThemeData(
        color: tokens.border,
        thickness: borderW,
        space: 1,
      ),
    );
  }

  static ThemeData get darkTheme => buildTheme(AegisThemeVariant.dark);
  static ThemeData get lightTheme => buildTheme(AegisThemeVariant.light);
  static ThemeData get highContrastTheme =>
      buildTheme(AegisThemeVariant.highContrast);
}
