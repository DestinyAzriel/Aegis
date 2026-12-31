import 'package:flutter/material.dart';

/// Density preset for Aegis UI surfaces.
enum AegisDensity { comfortable, compact }

/// Theme variant for Aegis UI surfaces.
enum AegisThemeVariant { light, dark, highContrast }

/// Immutable token set for Professional Mode (and shared semantic tokens).
@immutable
class AegisColorTokens {
  final Color background;
  final Color panel;
  final Color border;
  final Color textPrimary;
  final Color textMuted;
  final Color primary;
  final Color onPrimary;
  final Color success;
  final Color warning;
  final Color danger;
  final Color selectedRow;
  final Color checkpointTint;

  const AegisColorTokens({
    required this.background,
    required this.panel,
    required this.border,
    required this.textPrimary,
    required this.textMuted,
    required this.primary,
    required this.onPrimary,
    required this.success,
    required this.warning,
    required this.danger,
    required this.selectedRow,
    required this.checkpointTint,
  });
}

/// Shared design tokens for Simple Mode and Professional Mode (v3 specification).
class AegisTokens {
  AegisTokens._();

  // ── Brand Tokens (Cut A, floating bar — single-colour only) ─────────────────
  static const Color brandNavy = Color(0xFF16293F);
  static const Color brandNavyDark = Color(0xFFEEF3FA);

  // ── Simple Mode Light Tokens (v3) ───────────────────────────────────────────
  static const Color lightBackground = Color(0xFFF3F5F8);
  static const Color lightSurface = Color(0xFFFFFFFF);
  static const Color lightBorder = Color(0xFFE2E6EC);
  static const Color lightDivider = Color(0xFFEDF0F4);
  static const Color lightText = Color(0xFF101828);
  static const Color lightMuted = Color(0xFF525D70);
  static const Color lightPrimary = Color(0xFF1F5FD0);
  static const Color lightPrimaryHover = Color(0xFF194EB0);
  static const Color lightPrimaryTint = Color(0xFFE6EEFC);
  static const Color lightSelectedRow = Color(0xFFF4F8FF);
  static const Color lightTrack = Color(0xFFE4E8EE);
  static const Color lightSuccess = Color(0xFF166E40);
  static const Color lightSuccessTint = Color(0xFFE4F4EB);
  static const Color lightWarningText = Color(0xFF8A5300);
  static const Color lightWarningTint = Color(0xFFFFF1D6);
  static const Color lightNeutralChipText = Color(0xFF475569);
  static const Color lightNeutralChipTint = Color(0xFFE4E8EE);
  static const Color lightDanger = Color(0xFFB3261E);

  // ── Typography ──────────────────────────────────────────────────────────────
  static const String uiFontFamily = 'Segoe UI Variable';
  static const List<String> uiFontFallbacks = [
    'Segoe UI',
    'IBMPlexSans',
    '-apple-system',
    'BlinkMacSystemFont',
    'Roboto',
    'Helvetica Neue',
    'sans-serif',
  ];

  static const String monoFontFamily = 'Consolas';
  static const List<String> monoFontFallbacks = [
    'Cascadia Mono',
    'Courier New',
    'monospace',
  ];

  // ── Radii & Borders (v3) ────────────────────────────────────────────────────
  static const double radiusCard = 12.0;
  static const double radiusButton = 8.0;
  static const double radiusInput = 8.0;
  static const double radiusChip = 10.0;
  static const double radiusIconTile = 10.0;
  static const double radiusThumbnail = 8.0;
  static const double borderWidth = 1.0;
  static const double selectedBorderWidth = 2.0;

  // ── Spacing (4 px grid) ─────────────────────────────────────────────────────
  static const double space1 = 4.0;
  static const double space2 = 8.0;
  static const double space3 = 12.0;
  static const double space4 = 16.0;
  static const double space5 = 20.0;
  static const double space6 = 24.0;
  static const double space8 = 32.0;

  // ── Heights (v3) ────────────────────────────────────────────────────────────
  static const double heightTopBar = 56.0;
  static const double heightStepperRow = 48.0;
  static const double heightActionBar = 72.0;
  static const double heightDriveRow = 76.0;
  static const double heightPrimaryButton = 40.0;
  static const double heightPrimaryCta = 44.0;

  // ── Card Shadow (v3) ────────────────────────────────────────────────────────
  static const List<BoxShadow> cardShadow = [
    BoxShadow(
      color: Color(0x0D101828), // rgba(16,24,40,.05)
      blurRadius: 2,
      offset: Offset(0, 1),
    ),
  ];

  // ── Professional Mode Palettes ──────────────────────────────────────────────
  /// Default dark forensic palette from the visual specification.
  /// Note: `onPrimary` is `#12161C` (5.51:1 on `#4C8DF0`) instead of `#FFFFFF`
  /// (`3.29:1`, below WCAG AA 4.5:1).
  static const AegisColorTokens professionalDark = AegisColorTokens(
    background: Color(0xFF12161C),
    panel: Color(0xFF171C24),
    border: Color(0xFF2A313C),
    textPrimary: Color(0xFFE6EAF0),
    textMuted: Color(0xFF9AA6B5),
    primary: Color(0xFF4C8DF0),
    onPrimary: Color(0xFF12161C),
    success: Color(0xFF3FBF7F),
    warning: Color(0xFFE0A240),
    danger: Color(0xFFF0746B),
    selectedRow: Color(0xFF223049),
    checkpointTint: Color(0x1A3FBF7F),
  );

  /// Light palette for Professional Mode (matches Simple Mode AA contrast).
  static const AegisColorTokens professionalLight = AegisColorTokens(
    background: lightBackground,
    panel: lightSurface,
    border: lightBorder,
    textPrimary: lightText,
    textMuted: lightMuted,
    primary: lightPrimary,
    onPrimary: Color(0xFFFFFFFF),
    success: lightSuccess,
    warning: lightWarningText,
    danger: lightDanger,
    selectedRow: lightSelectedRow,
    checkpointTint: Color(0x141B7F4B),
  );

  /// High-contrast AAA (>= 7:1) palette for Professional Mode.
  static const AegisColorTokens professionalHighContrast = AegisColorTokens(
    background: Color(0xFF000000),
    panel: Color(0xFF0A0A0A),
    border: Color(0xFFFFFFFF),
    textPrimary: Color(0xFFFFFFFF),
    textMuted: Color(0xFFCCCCCC),
    primary: Color(0xFF7EC8FF),
    onPrimary: Color(0xFF000000),
    success: Color(0xFF6EE7A0),
    warning: Color(0xFFFFD580),
    danger: Color(0xFFFF8A80),
    selectedRow: Color(0xFF142A4A),
    checkpointTint: Color(0x246EE7A0),
  );

  static AegisColorTokens professionalTokens(AegisThemeVariant variant) {
    switch (variant) {
      case AegisThemeVariant.light:
        return professionalLight;
      case AegisThemeVariant.dark:
        return professionalDark;
      case AegisThemeVariant.highContrast:
        return professionalHighContrast;
    }
  }
}
