import 'package:flutter/material.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Compact horizontal tile for "OTHER PLACES" (Recycle Bin, Desktop,
/// Choose a folder..., Open a disk image...).
class AegisPlaceTile extends StatefulWidget {
  final IconData icon;
  final String title;
  final String subtitle;
  final bool selected;
  final VoidCallback? onTap;
  final bool isDark;

  const AegisPlaceTile({
    super.key,
    required this.icon,
    required this.title,
    required this.subtitle,
    this.selected = false,
    this.onTap,
    this.isDark = false,
  });

  @override
  State<AegisPlaceTile> createState() => _AegisPlaceTileState();
}

class _AegisPlaceTileState extends State<AegisPlaceTile> {
  bool _hovered = false;
  bool _focused = false;

  @override
  Widget build(BuildContext context) {
    final Color primary =
        widget.isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;
    final Color bg = widget.selected
        ? (widget.isDark
            ? SimpleTheme.selectedRowDark
            : SimpleTheme.selectedRowLight)
        : (widget.isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight);
    final Color border = (widget.selected || _focused)
        ? primary
        : (_hovered
            ? primary.withValues(alpha: 0.45)
            : (widget.isDark
                ? SimpleTheme.borderDark
                : SimpleTheme.borderLight));
    final Color textPrimary = widget.isDark
        ? SimpleTheme.textPrimaryDark
        : SimpleTheme.textPrimaryLight;
    final Color textMuted =
        widget.isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;

    return Semantics(
      button: true,
      selected: widget.selected,
      label: '${widget.title}, ${widget.subtitle}',
      child: FocusableActionDetector(
        onShowHoverHighlight: (v) => setState(() => _hovered = v),
        onShowFocusHighlight: (v) => setState(() => _focused = v),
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
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
            decoration: BoxDecoration(
              color: bg,
              borderRadius: BorderRadius.circular(AegisTokens.radiusCard),
              border: Border.all(
                color: border,
                width: (widget.selected || _focused)
                    ? AegisTokens.selectedBorderWidth
                    : AegisTokens.borderWidth,
              ),
              boxShadow: widget.isDark ? null : AegisTokens.cardShadow,
            ),
            child: Row(
              children: [
                Icon(
                  widget.icon,
                  size: 18,
                  color: widget.selected ? primary : textMuted,
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(
                        widget.title,
                        style: TextStyle(
                          fontFamily: SimpleTheme.fontFamily,
                          fontFamilyFallback: SimpleTheme.fontFallbacks,
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: textPrimary,
                        ),
                        overflow: TextOverflow.ellipsis,
                      ),
                      const SizedBox(height: 2),
                      Text(
                        widget.subtitle,
                        style: SimpleTheme.caption(
                          context,
                          isDark: widget.isDark,
                        ).copyWith(fontSize: 11.5),
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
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
