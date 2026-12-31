import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Three stat boxes for Screen 3 (Recover summary):
/// Fully recovered, Recovered but damaged, Could not recover (with "See why").
class AegisResultSummary extends StatelessWidget {
  final int fullyRecovered;
  final int recoveredButDamaged;
  final int couldNotRecover;
  final VoidCallback? onSeeWhy;
  final bool isDark;

  const AegisResultSummary({
    super.key,
    required this.fullyRecovered,
    required this.recoveredButDamaged,
    required this.couldNotRecover,
    this.onSeeWhy,
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final Color success =
        isDark ? SimpleTheme.successDark : SimpleTheme.successLight;
    final Color successTint =
        isDark ? SimpleTheme.successTintDark : SimpleTheme.successTintLight;
    final Color warning =
        isDark ? SimpleTheme.warningDark : SimpleTheme.warningLight;
    final Color warningTint =
        isDark ? SimpleTheme.warningTintDark : SimpleTheme.warningTintLight;
    final Color neutralFg = isDark
        ? SimpleTheme.textMutedDark
        : SimpleTheme.neutralChipTextLight;
    final Color neutralTint = isDark
        ? SimpleTheme.borderDark
        : SimpleTheme.neutralChipTintLight;

    return Row(
      children: [
        Expanded(
          child: _StatBox(
            icon: LucideIcons.check,
            iconColor: success,
            iconBg: successTint,
            count: fullyRecovered,
            label: 'Fully recovered',
            isDark: isDark,
          ),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: _StatBox(
            icon: LucideIcons.alertCircle,
            iconColor: warning,
            iconBg: warningTint,
            count: recoveredButDamaged,
            label: 'Recovered but damaged',
            isDark: isDark,
          ),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: _StatBox(
            icon: LucideIcons.x,
            iconColor: neutralFg,
            iconBg: neutralTint,
            count: couldNotRecover,
            label: 'Could not recover',
            actionLabel: couldNotRecover > 0 ? 'See why' : null,
            onAction: onSeeWhy,
            isDark: isDark,
          ),
        ),
      ],
    );
  }
}

class _StatBox extends StatelessWidget {
  final IconData icon;
  final Color iconColor;
  final Color iconBg;
  final int count;
  final String label;
  final String? actionLabel;
  final VoidCallback? onAction;
  final bool isDark;

  const _StatBox({
    required this.icon,
    required this.iconColor,
    required this.iconBg,
    required this.count,
    required this.label,
    this.actionLabel,
    this.onAction,
    required this.isDark,
  });

  @override
  Widget build(BuildContext context) {
    final Color border =
        isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight;
    final Color textPrimary =
        isDark ? SimpleTheme.textPrimaryDark : SimpleTheme.textPrimaryLight;
    final Color textMuted =
        isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;
    final Color primary =
        isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
      decoration: BoxDecoration(
        color: isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight,
        borderRadius: BorderRadius.circular(AegisTokens.radiusCard),
        border: Border.all(color: border),
      ),
      child: Row(
        children: [
          Container(
            width: 30,
            height: 30,
            decoration: BoxDecoration(
              color: iconBg,
              shape: BoxShape.circle,
            ),
            alignment: Alignment.center,
            child: Icon(icon, size: 15, color: iconColor),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  '$count',
                  style: SimpleTheme.tabularFigures(
                    fontSize: 18,
                    weight: FontWeight.w600,
                    color: textPrimary,
                  ),
                ),
                const SizedBox(height: 1),
                Text(
                  label,
                  style: TextStyle(
                    fontFamily: SimpleTheme.fontFamily,
                    fontFamilyFallback: SimpleTheme.fontFallbacks,
                    fontSize: 12,
                    color: textMuted,
                  ),
                ),
                if (actionLabel != null && onAction != null) ...[
                  const SizedBox(height: 2),
                  InkWell(
                    onTap: onAction,
                    child: Text(
                      actionLabel!,
                      style: TextStyle(
                        fontFamily: SimpleTheme.fontFamily,
                        fontFamilyFallback: SimpleTheme.fontFallbacks,
                        fontSize: 12,
                        fontWeight: FontWeight.w500,
                        color: primary,
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}
