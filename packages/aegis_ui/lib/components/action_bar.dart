import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';
import 'buttons.dart';

/// Sticky bottom action bar (72 px height) for Simple Mode screens.
///
/// Supports either:
/// - Choose screen mode: leading reassurance widget + primary CTA
/// - Scan & review mode: selection summary + Save-to field + "Different drive"
///   validation + primary CTA
class AegisActionBar extends StatelessWidget {
  final Widget leading;
  final String? saveToPath;
  final VoidCallback? onChooseDestination;
  final bool? isDifferentDriveValid;
  final String? destinationStatusText;
  final String primaryLabel;
  final VoidCallback? onPrimaryPressed;
  final bool primaryLoading;
  final String? primaryDisabledReason;
  final bool isDark;

  const AegisActionBar({
    super.key,
    required this.leading,
    this.saveToPath,
    this.onChooseDestination,
    this.isDifferentDriveValid,
    this.destinationStatusText,
    required this.primaryLabel,
    this.onPrimaryPressed,
    this.primaryLoading = false,
    this.primaryDisabledReason,
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final Color surface =
        isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight;
    final Color border =
        isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight;
    final Color textPrimary =
        isDark ? SimpleTheme.textPrimaryDark : SimpleTheme.textPrimaryLight;
    final Color textMuted =
        isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;
    final Color success =
        isDark ? SimpleTheme.successDark : SimpleTheme.successLight;
    final Color warning =
        isDark ? SimpleTheme.warningDark : SimpleTheme.warningLight;

    return Container(
      height: AegisTokens.heightActionBar,
      padding: const EdgeInsets.symmetric(horizontal: 28),
      decoration: BoxDecoration(
        color: surface,
        border: Border(
          top: BorderSide(color: border, width: AegisTokens.borderWidth),
        ),
      ),
      child: Row(
        children: [
          Expanded(child: leading),
          if (saveToPath != null) ...[
            Text(
              'Save to',
              style: SimpleTheme.caption(context, isDark: isDark),
            ),
            const SizedBox(width: 10),
            Flexible(
              child: InkWell(
                onTap: onChooseDestination,
                borderRadius: BorderRadius.circular(AegisTokens.radiusInput),
                child: Container(
                  constraints:
                      const BoxConstraints(minWidth: 110, maxWidth: 240),
                  padding:
                      const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  decoration: BoxDecoration(
                    color: isDark
                        ? SimpleTheme.backgroundDark
                        : SimpleTheme.surfaceLight,
                    borderRadius:
                        BorderRadius.circular(AegisTokens.radiusInput),
                    border: Border.all(color: border),
                  ),
                  child: Text(
                    saveToPath!,
                    style: TextStyle(
                      fontFamily: SimpleTheme.fontFamily,
                      fontFamilyFallback: SimpleTheme.fontFallbacks,
                      fontSize: 13,
                      color: textPrimary,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
              ),
            ),
            if (destinationStatusText != null) ...[
              const SizedBox(width: 12),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(
                    isDifferentDriveValid == true
                        ? LucideIcons.check
                        : LucideIcons.alertTriangle,
                    size: 14,
                    color: isDifferentDriveValid == true ? success : warning,
                  ),
                  const SizedBox(width: 5),
                  Text(
                    destinationStatusText!,
                    style: TextStyle(
                      fontFamily: SimpleTheme.fontFamily,
                      fontFamilyFallback: SimpleTheme.fontFallbacks,
                      fontSize: 12.5,
                      fontWeight: FontWeight.w500,
                      color: isDifferentDriveValid == true
                          ? success
                          : (isDifferentDriveValid == false
                              ? warning
                              : textMuted),
                    ),
                  ),
                ],
              ),
            ],
            const SizedBox(width: 18),
          ],
          AegisPrimaryButton(
            label: primaryLabel,
            onPressed: onPrimaryPressed,
            loading: primaryLoading,
            isCta: true,
            disabledReason: primaryDisabledReason,
            isDark: isDark,
          ),
        ],
      ),
    );
  }
}
