import 'package:flutter/material.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Primary action button (40 px standard height, or 44 px for main CTA).
/// Supports default, hover, pressed, focus ring, disabled, and loading states.
class AegisPrimaryButton extends StatelessWidget {
  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool loading;
  final bool isCta;
  final bool isDanger;
  final String? disabledReason;
  final bool isDark;

  const AegisPrimaryButton({
    super.key,
    required this.label,
    this.onPressed,
    this.icon,
    this.loading = false,
    this.isCta = false,
    this.isDanger = false,
    this.disabledReason,
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final bool enabled = onPressed != null && !loading;
    final Color bg = isDanger
        ? (isDark ? SimpleTheme.dangerDark : SimpleTheme.dangerLight)
        : (isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight);
    final Color fg = isDark ? const Color(0xFF12161C) : Colors.white;
    final double height =
        isCta ? AegisTokens.heightPrimaryCta : AegisTokens.heightPrimaryButton;

    Widget btn = SizedBox(
      height: height,
      child: FilledButton(
        onPressed: enabled ? onPressed : null,
        style: FilledButton.styleFrom(
          backgroundColor: bg,
          foregroundColor: fg,
          disabledBackgroundColor:
              isDark ? SimpleTheme.borderDark : AegisTokens.lightTrack,
          disabledForegroundColor:
              isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight,
          padding: const EdgeInsets.symmetric(horizontal: 20),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
          ),
          textStyle: TextStyle(
            fontFamily: SimpleTheme.fontFamily,
            fontFamilyFallback: SimpleTheme.fontFallbacks,
            fontSize: 13.5,
            fontWeight: FontWeight.w600,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (loading) ...[
              SizedBox(
                width: 15,
                height: 15,
                child: CircularProgressIndicator(
                  strokeWidth: 2,
                  color: fg,
                ),
              ),
              const SizedBox(width: 8),
            ] else if (icon != null) ...[
              Icon(icon, size: 16),
              const SizedBox(width: 8),
            ],
            Flexible(
              child: Text(
                label,
                overflow: TextOverflow.ellipsis,
                maxLines: 1,
              ),
            ),
          ],
        ),
      ),
    );

    if (!enabled && disabledReason != null && disabledReason!.isNotEmpty) {
      btn = Tooltip(message: disabledReason!, child: btn);
    }

    return btn;
  }
}

/// Secondary outlined button (40 px height) matching v3 tokens.
class AegisSecondaryButton extends StatelessWidget {
  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool loading;
  final bool isDark;

  const AegisSecondaryButton({
    super.key,
    required this.label,
    this.onPressed,
    this.icon,
    this.loading = false,
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final bool enabled = onPressed != null && !loading;
    final Color bg =
        isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight;
    final Color fg =
        isDark ? SimpleTheme.textPrimaryDark : SimpleTheme.textPrimaryLight;
    final Color border =
        isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight;

    return SizedBox(
      height: AegisTokens.heightPrimaryButton,
      child: OutlinedButton(
        onPressed: enabled ? onPressed : null,
        style: OutlinedButton.styleFrom(
          backgroundColor: bg,
          foregroundColor: fg,
          side: BorderSide(color: border, width: AegisTokens.borderWidth),
          padding: const EdgeInsets.symmetric(horizontal: 16),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
          ),
          textStyle: TextStyle(
            fontFamily: SimpleTheme.fontFamily,
            fontFamilyFallback: SimpleTheme.fontFallbacks,
            fontSize: 13.5,
            fontWeight: FontWeight.w500,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (loading) ...[
              SizedBox(
                width: 14,
                height: 14,
                child: CircularProgressIndicator(strokeWidth: 2, color: fg),
              ),
              const SizedBox(width: 8),
            ] else if (icon != null) ...[
              Icon(icon, size: 16),
              const SizedBox(width: 8),
            ],
            Flexible(
              child: Text(
                label,
                overflow: TextOverflow.ellipsis,
                maxLines: 1,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
