import 'package:flutter/material.dart';
import '../theme/simple_theme.dart';
import 'buttons.dart';
import 'card.dart';
import 'chip.dart';

/// Top progress card for Screen 2 (Scan & review).
///
/// Renders title ("Scanning `<location>`"), stage chip (e.g. "Deep scan · 38%"),
/// status note ("Quick scan finished. Files below are ready to recover now."),
/// thin progress bar, stats line (files found, bytes checked, time left), and
/// Pause / Stop buttons.
class AegisProgressHeader extends StatelessWidget {
  final String title;
  final String stageLabel;
  final AegisChipVariant stageVariant;
  final String? subtitle;
  final double progress; // 0.0 to 1.0
  final String filesFoundText;
  final String bytesCheckedText;
  final String timeLeftText;
  final bool isPaused;
  final bool isFinished;
  final VoidCallback? onPauseResume;
  final VoidCallback? onStop;
  final bool isDark;

  const AegisProgressHeader({
    super.key,
    required this.title,
    required this.stageLabel,
    this.stageVariant = AegisChipVariant.primary,
    this.subtitle,
    required this.progress,
    required this.filesFoundText,
    required this.bytesCheckedText,
    required this.timeLeftText,
    this.isPaused = false,
    this.isFinished = false,
    this.onPauseResume,
    this.onStop,
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final Color primary =
        isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;
    final Color track =
        isDark ? SimpleTheme.trackDark : SimpleTheme.trackLight;
    final Color textMuted =
        isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;

    return AegisCard(
      isDark: isDark,
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            children: [
              Expanded(
                child: Wrap(
                  spacing: 10,
                  runSpacing: 6,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    Text(
                      title,
                      style: SimpleTheme.sectionHeader(context, isDark: isDark),
                    ),
                    AegisChip(
                      label: stageLabel,
                      variant: stageVariant,
                      isDark: isDark,
                    ),
                    if (subtitle != null && subtitle!.isNotEmpty)
                      Text(
                        subtitle!,
                        style: SimpleTheme.caption(context, isDark: isDark),
                      ),
                  ],
                ),
              ),
              if (!isFinished) ...[
                const SizedBox(width: 12),
                if (onPauseResume != null)
                  AegisSecondaryButton(
                    label: isPaused ? 'Resume' : 'Pause',
                    onPressed: onPauseResume,
                    isDark: isDark,
                  ),
                if (onStop != null) ...[
                  const SizedBox(width: 8),
                  AegisSecondaryButton(
                    label: 'Stop',
                    onPressed: onStop,
                    isDark: isDark,
                  ),
                ],
              ],
            ],
          ),
          const SizedBox(height: 12),
          ClipRRect(
            borderRadius: BorderRadius.circular(3),
            child: LinearProgressIndicator(
              value: progress.clamp(0.0, 1.0),
              minHeight: 5,
              backgroundColor: track,
              valueColor: AlwaysStoppedAnimation<Color>(primary),
            ),
          ),
          const SizedBox(height: 10),
          Wrap(
            spacing: 20,
            runSpacing: 4,
            children: [
              Text(
                filesFoundText,
                style: SimpleTheme.tabularFigures(
                  fontSize: 12.5,
                  weight: FontWeight.w600,
                  color: isDark
                      ? SimpleTheme.textPrimaryDark
                      : SimpleTheme.textPrimaryLight,
                ),
              ),
              Text(
                bytesCheckedText,
                style: SimpleTheme.tabularFigures(
                  fontSize: 12.5,
                  color: textMuted,
                ),
              ),
              Text(
                timeLeftText,
                style: SimpleTheme.caption(context, isDark: isDark),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
