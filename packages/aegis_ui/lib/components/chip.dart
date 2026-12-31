import 'package:flutter/material.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Semantic variants for [AegisChip].
enum AegisChipVariant { neutral, primary, success, warning }

/// Compact status or metadata chip matching the v3 token set.
/// Radius 10 px, 11 px / w600 text.
class AegisChip extends StatelessWidget {
  final String label;
  final AegisChipVariant variant;
  final IconData? icon;
  final bool isDark;

  const AegisChip({
    super.key,
    required this.label,
    this.variant = AegisChipVariant.neutral,
    this.icon,
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final (Color bg, Color fg) = _colors();

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(AegisTokens.radiusChip),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 12, color: fg),
            const SizedBox(width: 4),
          ],
          Text(
            label,
            style: SimpleTheme.chipLabel(color: fg),
          ),
        ],
      ),
    );
  }

  (Color, Color) _colors() {
    switch (variant) {
      case AegisChipVariant.primary:
        return isDark
            ? (SimpleTheme.primaryTintDark, SimpleTheme.primaryDark)
            : (SimpleTheme.primaryTintLight, SimpleTheme.primaryLight);
      case AegisChipVariant.success:
        return isDark
            ? (SimpleTheme.successTintDark, SimpleTheme.successDark)
            : (SimpleTheme.successTintLight, SimpleTheme.successLight);
      case AegisChipVariant.warning:
        return isDark
            ? (SimpleTheme.warningTintDark, SimpleTheme.warningDark)
            : (SimpleTheme.warningTintLight, SimpleTheme.warningLight);
      case AegisChipVariant.neutral:
        return isDark
            ? (SimpleTheme.borderDark, SimpleTheme.textMutedDark)
            : (SimpleTheme.neutralChipTintLight,
                SimpleTheme.neutralChipTextLight);
    }
  }
}
