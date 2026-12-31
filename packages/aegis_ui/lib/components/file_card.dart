import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';
import 'chip.dart';

/// Card representing a recoverable file in the 3-column Scan & review grid.
///
/// Displays thumbnail (8 px radius) with status chip overlay (top-left) and
/// selection checkbox (top-right), file name, tabular size/date, and optional
/// "Opens correctly" verification line (shown only when `opensCorrectly == true`).
class AegisFileCard extends StatefulWidget {
  final String fileName;
  final String sizeAndDate;
  final String statusLabel;
  final AegisChipVariant statusVariant;
  final bool? opensCorrectly;
  final bool selected;
  final bool focusedItem;
  final Widget? thumbnail;
  final IconData fallbackIcon;
  final VoidCallback? onTap;
  final VoidCallback? onToggleSelect;
  final bool isDark;

  const AegisFileCard({
    super.key,
    required this.fileName,
    required this.sizeAndDate,
    required this.statusLabel,
    required this.statusVariant,
    this.opensCorrectly,
    this.selected = false,
    this.focusedItem = false,
    this.thumbnail,
    this.fallbackIcon = LucideIcons.fileText,
    this.onTap,
    this.onToggleSelect,
    this.isDark = false,
  });

  @override
  State<AegisFileCard> createState() => _AegisFileCardState();
}

class _AegisFileCardState extends State<AegisFileCard> {
  bool _hovered = false;
  bool _hasFocus = false;

  @override
  Widget build(BuildContext context) {
    final Color primary =
        widget.isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;
    final Color bg =
        widget.isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight;
    final Color borderColor = (widget.selected || widget.focusedItem || _hasFocus)
        ? primary
        : (_hovered
            ? primary.withValues(alpha: 0.5)
            : (widget.isDark
                ? SimpleTheme.borderDark
                : SimpleTheme.borderLight));
    final double borderWidth =
        (widget.selected || widget.focusedItem || _hasFocus)
            ? AegisTokens.selectedBorderWidth
            : AegisTokens.borderWidth;
    final Color textPrimary = widget.isDark
        ? SimpleTheme.textPrimaryDark
        : SimpleTheme.textPrimaryLight;
    final Color textMuted =
        widget.isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;
    final Color success =
        widget.isDark ? SimpleTheme.successDark : SimpleTheme.successLight;
    final Color thumbBg = widget.isDark
        ? SimpleTheme.thumbnailPlaceholderDark
        : SimpleTheme.thumbnailPlaceholderLight;

    return Semantics(
      button: true,
      selected: widget.selected,
      label:
          '${widget.fileName}, ${widget.sizeAndDate}, ${widget.statusLabel}${widget.opensCorrectly == true ? ', Opens correctly' : ''}',
      child: FocusableActionDetector(
        onShowHoverHighlight: (v) => setState(() => _hovered = v),
        onShowFocusHighlight: (v) => setState(() => _hasFocus = v),
        mouseCursor: SystemMouseCursors.click,
        actions: {
          ActivateIntent: CallbackAction<ActivateIntent>(
            onInvoke: (_) {
              widget.onTap?.call();
              return null;
            },
          ),
        },
        child: GestureDetector(
          onTap: widget.onTap,
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 120),
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: bg,
              borderRadius: BorderRadius.circular(AegisTokens.radiusCard),
              border: Border.all(color: borderColor, width: borderWidth),
              boxShadow: widget.isDark ? null : AegisTokens.cardShadow,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                // Thumbnail area with overlaid status chip + checkbox
                Expanded(
                  child: ClipRRect(
                    borderRadius:
                        BorderRadius.circular(AegisTokens.radiusThumbnail),
                    child: Stack(
                      fit: StackFit.expand,
                      children: [
                        Container(
                          color: thumbBg,
                          child: widget.thumbnail ??
                              Center(
                                child: Icon(
                                  widget.fallbackIcon,
                                  size: 32,
                                  color: textMuted,
                                ),
                              ),
                        ),
                        Positioned(
                          top: 8,
                          left: 8,
                          child: AegisChip(
                            label: widget.statusLabel,
                            variant: widget.statusVariant,
                            isDark: widget.isDark,
                          ),
                        ),
                        Positioned(
                          top: 8,
                          right: 8,
                          child: GestureDetector(
                            onTap: widget.onToggleSelect,
                            child: Semantics(
                              checked: widget.selected,
                              label: 'Select ${widget.fileName}',
                              child: Container(
                                width: 20,
                                height: 20,
                                decoration: BoxDecoration(
                                  color: widget.selected
                                      ? primary
                                      : Colors.white.withValues(alpha: 0.92),
                                  borderRadius: BorderRadius.circular(5),
                                  border: Border.all(
                                    color: widget.selected
                                        ? primary
                                        : SimpleTheme.borderLight,
                                    width: 1.5,
                                  ),
                                ),
                                child: widget.selected
                                    ? const Icon(
                                        LucideIcons.check,
                                        size: 13,
                                        color: Colors.white,
                                      )
                                    : null,
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 10),
                Text(
                  widget.fileName,
                  style: TextStyle(
                    fontFamily: SimpleTheme.fontFamily,
                    fontFamilyFallback: SimpleTheme.fontFallbacks,
                    fontSize: 13.5,
                    fontWeight: FontWeight.w600,
                    color: textPrimary,
                  ),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 2),
                Text(
                  widget.sizeAndDate,
                  style: SimpleTheme.tabularFigures(
                    fontSize: 12,
                    color: textMuted,
                  ),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 4),
                SizedBox(
                  height: 16,
                  child: widget.opensCorrectly == true
                      ? Row(
                          children: [
                            Icon(LucideIcons.check, size: 12, color: success),
                            const SizedBox(width: 4),
                            Text(
                              'Opens correctly',
                              style: TextStyle(
                                fontFamily: SimpleTheme.fontFamily,
                                fontFamilyFallback: SimpleTheme.fontFallbacks,
                                fontSize: 11.5,
                                fontWeight: FontWeight.w500,
                                color: success,
                              ),
                            ),
                          ],
                        )
                      : const SizedBox.shrink(),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
