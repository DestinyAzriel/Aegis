import 'package:flutter/material.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Segmented control for switching between two or more mutually exclusive options
/// (e.g., `Simple | Professional` mode in the top bar).
class AegisSegmentedControl<T> extends StatelessWidget {
  final List<T> values;
  final T selected;
  final String Function(T value) labelBuilder;
  final ValueChanged<T> onChanged;
  final bool isDark;

  const AegisSegmentedControl({
    super.key,
    required this.values,
    required this.selected,
    required this.labelBuilder,
    required this.onChanged,
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final Color trackBg =
        isDark ? SimpleTheme.backgroundDark : AegisTokens.lightTrack;
    final Color border =
        isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight;

    return Container(
      padding: const EdgeInsets.all(2),
      decoration: BoxDecoration(
        color: trackBg,
        borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
        border: Border.all(color: border, width: 1),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: values.map((v) {
          final isSelected = v == selected;
          return _SegmentItem(
            label: labelBuilder(v),
            selected: isSelected,
            isDark: isDark,
            onTap: () => onChanged(v),
          );
        }).toList(),
      ),
    );
  }
}

class _SegmentItem extends StatefulWidget {
  final String label;
  final bool selected;
  final bool isDark;
  final VoidCallback onTap;

  const _SegmentItem({
    required this.label,
    required this.selected,
    required this.isDark,
    required this.onTap,
  });

  @override
  State<_SegmentItem> createState() => _SegmentItemState();
}

class _SegmentItemState extends State<_SegmentItem> {
  bool _hovered = false;
  bool _focused = false;

  @override
  Widget build(BuildContext context) {
    final Color activeBg =
        widget.isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight;
    final Color activeText = widget.isDark
        ? SimpleTheme.textPrimaryDark
        : SimpleTheme.textPrimaryLight;
    final Color inactiveText =
        widget.isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;
    final Color primary =
        widget.isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;

    return Semantics(
      button: true,
      selected: widget.selected,
      label: widget.label,
      child: FocusableActionDetector(
        onShowHoverHighlight: (v) => setState(() => _hovered = v),
        onShowFocusHighlight: (v) => setState(() => _focused = v),
        mouseCursor: SystemMouseCursors.click,
        actions: {
          ActivateIntent: CallbackAction<ActivateIntent>(
            onInvoke: (_) {
              widget.onTap();
              return null;
            },
          ),
        },
        child: GestureDetector(
          onTap: widget.onTap,
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 120),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
            decoration: BoxDecoration(
              color: widget.selected
                  ? activeBg
                  : (_hovered
                      ? activeBg.withValues(alpha: 0.45)
                      : Colors.transparent),
              borderRadius:
                  BorderRadius.circular(AegisTokens.radiusButton - 2),
              border: _focused
                  ? Border.all(color: primary, width: 1.5)
                  : Border.all(color: Colors.transparent, width: 1.5),
              boxShadow: widget.selected ? AegisTokens.cardShadow : null,
            ),
            child: Text(
              widget.label,
              style: TextStyle(
                fontFamily: SimpleTheme.fontFamily,
                fontFamilyFallback: SimpleTheme.fontFallbacks,
                fontSize: 12.5,
                fontWeight:
                    widget.selected ? FontWeight.w600 : FontWeight.w500,
                color: widget.selected ? activeText : inactiveText,
                height: 1.1,
              ),
            ),
          ),
        ),
      ),
    );
  }
}
