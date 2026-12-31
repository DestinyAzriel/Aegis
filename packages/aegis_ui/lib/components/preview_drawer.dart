import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';
import 'buttons.dart';
import 'card.dart';
import 'chip.dart';

/// Right-hand preview drawer for Screen 2 (Scan & review).
///
/// Shows larger preview, file name, category/size/date, coloured status block
/// with plain-English one-sentence reason, "Show technical details" toggle,
/// and optional "Try to repair" button for damaged items.
class AegisPreviewDrawer extends StatefulWidget {
  final String fileName;
  final String subtitle;
  final String statusLabel;
  final AegisChipVariant statusVariant;
  final String reason;
  final Widget? preview;
  final IconData fallbackIcon;
  final Map<String, String> technicalDetails;
  final bool canRepair;
  final bool repairing;
  final VoidCallback? onTryRepair;
  final bool isDark;

  const AegisPreviewDrawer({
    super.key,
    required this.fileName,
    required this.subtitle,
    required this.statusLabel,
    required this.statusVariant,
    required this.reason,
    this.preview,
    this.fallbackIcon = LucideIcons.fileText,
    this.technicalDetails = const {},
    this.canRepair = false,
    this.repairing = false,
    this.onTryRepair,
    this.isDark = false,
  });

  @override
  State<AegisPreviewDrawer> createState() => _AegisPreviewDrawerState();
}

class _AegisPreviewDrawerState extends State<AegisPreviewDrawer> {
  bool _showTech = false;

  @override
  Widget build(BuildContext context) {
    final Color primary =
        widget.isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;
    final Color textPrimary = widget.isDark
        ? SimpleTheme.textPrimaryDark
        : SimpleTheme.textPrimaryLight;
    final Color textMuted =
        widget.isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;
    final Color thumbBg = widget.isDark
        ? SimpleTheme.thumbnailPlaceholderDark
        : SimpleTheme.thumbnailPlaceholderLight;

    final (Color blockBg, Color blockFg) = _statusBlockColors();

    return SizedBox(
      width: 300,
      child: AegisCard(
        isDark: widget.isDark,
        padding: const EdgeInsets.all(16),
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              // Large preview box
              ClipRRect(
                borderRadius:
                    BorderRadius.circular(AegisTokens.radiusThumbnail),
                child: Container(
                  height: 168,
                  color: thumbBg,
                  child: widget.preview ??
                      Center(
                        child: Icon(
                          widget.fallbackIcon,
                          size: 44,
                          color: textMuted,
                        ),
                      ),
                ),
              ),
              const SizedBox(height: 14),
              Text(
                widget.fileName,
                style: TextStyle(
                  fontFamily: SimpleTheme.fontFamily,
                  fontFamilyFallback: SimpleTheme.fontFallbacks,
                  fontSize: 15,
                  fontWeight: FontWeight.w600,
                  color: textPrimary,
                ),
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
              ),
              const SizedBox(height: 4),
              Text(
                widget.subtitle,
                style: SimpleTheme.tabularFigures(
                  fontSize: 12.5,
                  color: textMuted,
                ),
              ),
              const SizedBox(height: 14),

              // Status explanation block
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: blockBg,
                  borderRadius:
                      BorderRadius.circular(AegisTokens.radiusButton),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      widget.statusLabel,
                      style: TextStyle(
                        fontFamily: SimpleTheme.fontFamily,
                        fontFamilyFallback: SimpleTheme.fontFallbacks,
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                        color: blockFg,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      widget.reason,
                      style: TextStyle(
                        fontFamily: SimpleTheme.fontFamily,
                        fontFamilyFallback: SimpleTheme.fontFallbacks,
                        fontSize: 12.5,
                        color: textPrimary,
                        height: 1.35,
                      ),
                    ),
                  ],
                ),
              ),

              if (widget.canRepair && widget.onTryRepair != null) ...[
                const SizedBox(height: 12),
                AegisSecondaryButton(
                  label: 'Try to repair',
                  onPressed: widget.onTryRepair,
                  loading: widget.repairing,
                  isDark: widget.isDark,
                ),
              ],

              const SizedBox(height: 12),
              InkWell(
                onTap: () => setState(() => _showTech = !_showTech),
                borderRadius: BorderRadius.circular(4),
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 4),
                  child: Text(
                    _showTech
                        ? 'Hide technical details'
                        : 'Show technical details',
                    style: TextStyle(
                      fontFamily: SimpleTheme.fontFamily,
                      fontFamilyFallback: SimpleTheme.fontFallbacks,
                      fontSize: 12.5,
                      fontWeight: FontWeight.w500,
                      color: primary,
                    ),
                  ),
                ),
              ),

              if (_showTech && widget.technicalDetails.isNotEmpty) ...[
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: widget.isDark
                        ? SimpleTheme.backgroundDark
                        : SimpleTheme.backgroundLight,
                    borderRadius:
                        BorderRadius.circular(AegisTokens.radiusButton),
                    border: Border.all(
                      color: widget.isDark
                          ? SimpleTheme.borderDark
                          : SimpleTheme.borderLight,
                    ),
                  ),
                  child: Column(
                    children: widget.technicalDetails.entries.map((e) {
                      return Padding(
                        padding: const EdgeInsets.symmetric(vertical: 2),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            SizedBox(
                              width: 96,
                              child: Text(
                                e.key,
                                style: SimpleTheme.caption(
                                  context,
                                  isDark: widget.isDark,
                                ).copyWith(fontSize: 11.5),
                              ),
                            ),
                            Expanded(
                              child: Text(
                                e.value,
                                style: SimpleTheme.tabularFigures(
                                  fontSize: 11.5,
                                  color: textPrimary,
                                ),
                              ),
                            ),
                          ],
                        ),
                      );
                    }).toList(),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  (Color, Color) _statusBlockColors() {
    switch (widget.statusVariant) {
      case AegisChipVariant.success:
        return widget.isDark
            ? (SimpleTheme.successTintDark, SimpleTheme.successDark)
            : (SimpleTheme.successTintLight, SimpleTheme.successLight);
      case AegisChipVariant.warning:
        return widget.isDark
            ? (SimpleTheme.warningTintDark, SimpleTheme.warningDark)
            : (SimpleTheme.warningTintLight, SimpleTheme.warningLight);
      case AegisChipVariant.primary:
        return widget.isDark
            ? (SimpleTheme.primaryTintDark, SimpleTheme.primaryDark)
            : (SimpleTheme.primaryTintLight, SimpleTheme.primaryLight);
      case AegisChipVariant.neutral:
        return widget.isDark
            ? (SimpleTheme.borderDark, SimpleTheme.textMutedDark)
            : (SimpleTheme.neutralChipTintLight,
                SimpleTheme.neutralChipTextLight);
    }
  }
}
