import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Toggle chip for "Looking for" file-type selection (Photos, Videos,
/// Documents, Audio, Archives). Shows a leading check icon when selected.
class AegisTypeChip extends StatefulWidget {
  final String label;
  final bool selected;
  final VoidCallback? onTap;
  final bool isDark;

  const AegisTypeChip({
    super.key,
    required this.label,
    required this.selected,
    this.onTap,
    this.isDark = false,
  });

  @override
  State<AegisTypeChip> createState() => _AegisTypeChipState();
}

class _AegisTypeChipState extends State<AegisTypeChip> {
  bool _hovered = false;
  bool _focused = false;

  @override
  Widget build(BuildContext context) {
    final Color primary =
        widget.isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;
    final Color bg = widget.selected
        ? (widget.isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight)
        : (widget.isDark
            ? SimpleTheme.backgroundDark
            : SimpleTheme.backgroundLight);
    final Color border = _focused
        ? primary
        : (widget.selected
            ? primary.withValues(alpha: 0.45)
            : (_hovered
                ? primary.withValues(alpha: 0.35)
                : (widget.isDark
                    ? SimpleTheme.borderDark
                    : SimpleTheme.borderLight)));
    final Color textColor = widget.selected
        ? (widget.isDark
            ? SimpleTheme.textPrimaryDark
            : SimpleTheme.textPrimaryLight)
        : (widget.isDark
            ? SimpleTheme.textMutedDark
            : SimpleTheme.textMutedLight);

    return Semantics(
      button: true,
      toggled: widget.selected,
      label: widget.label,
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
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
            decoration: BoxDecoration(
              color: bg,
              borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
              border: Border.all(
                color: border,
                width: _focused ? 2 : AegisTokens.borderWidth,
              ),
              boxShadow: widget.selected && !widget.isDark
                  ? AegisTokens.cardShadow
                  : null,
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (widget.selected) ...[
                  Icon(LucideIcons.check, size: 13, color: primary),
                  const SizedBox(width: 6),
                ],
                Text(
                  widget.label,
                  style: TextStyle(
                    fontFamily: SimpleTheme.fontFamily,
                    fontFamilyFallback: SimpleTheme.fontFallbacks,
                    fontSize: 13,
                    fontWeight:
                        widget.selected ? FontWeight.w500 : FontWeight.w400,
                    color: textColor,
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
