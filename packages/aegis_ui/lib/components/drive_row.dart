import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';
import 'chip.dart';

/// Single drive row inside the Choose screen drive list card (76 px height).
///
/// Renders radio indicator, 10 px icon tile, drive name + metadata chips
/// (`SSD`/`HDD`/`Removable` + optional `Low space`), capacity bar (turns amber
/// when used > 95%), and free-space text. Never relies on colour alone.
class AegisDriveRow extends StatefulWidget {
  final String name;
  final String subtitle;
  final IconData icon;
  final String? driveTypeLabel;
  final bool isLowSpace;
  final double usedRatio; // 0.0 to 1.0
  final String freeText;
  final bool selected;
  final bool enabled;
  final VoidCallback? onTap;
  final bool isDark;

  const AegisDriveRow({
    super.key,
    required this.name,
    required this.subtitle,
    this.icon = LucideIcons.hardDrive,
    this.driveTypeLabel,
    this.isLowSpace = false,
    required this.usedRatio,
    required this.freeText,
    this.selected = false,
    this.enabled = true,
    this.onTap,
    this.isDark = false,
  });

  @override
  State<AegisDriveRow> createState() => _AegisDriveRowState();
}

class _AegisDriveRowState extends State<AegisDriveRow> {
  bool _hovered = false;
  bool _focused = false;

  @override
  Widget build(BuildContext context) {
    final Color primary =
        widget.isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;
    final Color textPrimary = widget.isDark
        ? SimpleTheme.textPrimaryDark
        : SimpleTheme.textPrimaryLight;
    final Color textMuted =
        widget.isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;
    final Color border =
        widget.isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight;
    final Color selectedBg = widget.isDark
        ? SimpleTheme.selectedRowDark
        : SimpleTheme.selectedRowLight;
    final Color track =
        widget.isDark ? SimpleTheme.trackDark : SimpleTheme.trackLight;
    final bool highUsage = widget.usedRatio > 0.95;
    final Color barColor = highUsage
        ? (widget.isDark ? SimpleTheme.warningDark : SimpleTheme.warningLight)
        : primary;

    return Semantics(
      button: true,
      selected: widget.selected,
      enabled: widget.enabled,
      label: '${widget.name}, ${widget.subtitle}, ${widget.freeText}',
      child: FocusableActionDetector(
        enabled: widget.enabled,
        onShowHoverHighlight: (v) => setState(() => _hovered = v),
        onShowFocusHighlight: (v) => setState(() => _focused = v),
        mouseCursor: widget.enabled
            ? SystemMouseCursors.click
            : SystemMouseCursors.basic,
        actions: {
          ActivateIntent: CallbackAction<ActivateIntent>(
            onInvoke: (_) {
              widget.onTap?.call();
              return null;
            },
          ),
        },
        child: GestureDetector(
          onTap: widget.enabled ? widget.onTap : null,
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 120),
            constraints: const BoxConstraints(
              minHeight: AegisTokens.heightDriveRow,
            ),
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 10),
            decoration: BoxDecoration(
              color: widget.selected
                  ? selectedBg
                  : (_hovered
                      ? selectedBg.withValues(alpha: 0.45)
                      : Colors.transparent),
              border: _focused
                  ? Border.all(color: primary, width: 2)
                  : (widget.selected
                      ? Border.all(color: primary, width: 1.5)
                      : null),
              borderRadius: widget.selected || _focused
                  ? BorderRadius.circular(AegisTokens.radiusCard - 1)
                  : null,
            ),
            child: Row(
              children: [
                // Radio circle
                Container(
                  width: 18,
                  height: 18,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: widget.selected ? primary : Colors.transparent,
                    border: Border.all(
                      color: widget.selected ? primary : border,
                      width: widget.selected ? 5 : 1.5,
                    ),
                  ),
                  child: widget.selected
                      ? Center(
                          child: Container(
                            width: 6,
                            height: 6,
                            decoration: const BoxDecoration(
                              color: Colors.white,
                              shape: BoxShape.circle,
                            ),
                          ),
                        )
                      : null,
                ),
                const SizedBox(width: 14),

                // 10 px icon tile
                Container(
                  width: 38,
                  height: 38,
                  decoration: BoxDecoration(
                    color: widget.selected
                        ? (widget.isDark
                            ? SimpleTheme.primaryTintDark
                            : SimpleTheme.primaryTintLight)
                        : track.withValues(alpha: 0.65),
                    borderRadius:
                        BorderRadius.circular(AegisTokens.radiusIconTile),
                  ),
                  alignment: Alignment.center,
                  child: Icon(
                    widget.icon,
                    size: 18,
                    color: widget.selected ? primary : textMuted,
                  ),
                ),
                const SizedBox(width: 14),

                // Name + chips + subtitle
                Expanded(
                  flex: 4,
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Flexible(
                            child: Text(
                              widget.name,
                              style: TextStyle(
                                fontFamily: SimpleTheme.fontFamily,
                                fontFamilyFallback: SimpleTheme.fontFallbacks,
                                fontSize: 14,
                                fontWeight: FontWeight.w600,
                                color: textPrimary,
                              ),
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                          if (widget.driveTypeLabel != null) ...[
                            const SizedBox(width: 8),
                            AegisChip(
                              label: widget.driveTypeLabel!,
                              variant: widget.driveTypeLabel == 'Removable'
                                  ? AegisChipVariant.primary
                                  : AegisChipVariant.neutral,
                              isDark: widget.isDark,
                            ),
                          ],
                          if (widget.isLowSpace) ...[
                            const SizedBox(width: 6),
                            AegisChip(
                              label: 'Low space',
                              variant: AegisChipVariant.warning,
                              icon: LucideIcons.alertTriangle,
                              isDark: widget.isDark,
                            ),
                          ],
                        ],
                      ),
                      const SizedBox(height: 3),
                      Text(
                        widget.subtitle,
                        style: SimpleTheme.caption(
                          context,
                          isDark: widget.isDark,
                        ).copyWith(
                          fontFeatures: const [FontFeature.tabularFigures()],
                        ),
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 24),

                // Capacity bar
                Expanded(
                  flex: 3,
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(3),
                    child: LinearProgressIndicator(
                      value: widget.usedRatio.clamp(0.0, 1.0),
                      minHeight: 6,
                      backgroundColor: track,
                      valueColor: AlwaysStoppedAnimation<Color>(barColor),
                    ),
                  ),
                ),
                const SizedBox(width: 20),

                // Free text
                SizedBox(
                  width: 96,
                  child: Text(
                    widget.freeText,
                    textAlign: TextAlign.right,
                    style: SimpleTheme.tabularFigures(
                      fontSize: 13,
                      color: textMuted,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
