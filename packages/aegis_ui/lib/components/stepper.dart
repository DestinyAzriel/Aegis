import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Descriptor for a single step in [AegisStepper].
@immutable
class AegisStepItem {
  /// Step label (e.g., 'Choose', 'Scan & review', 'Recover').
  final String label;

  /// Optional tooltip shown when the step is disabled or interactive.
  final String? tooltip;

  /// Whether the user can click this step right now.
  final bool enabled;

  const AegisStepItem({
    required this.label,
    this.tooltip,
    this.enabled = true,
  });
}

/// 3-step horizontal progress stepper matching the v3 Simple Mode top bar.
///
/// Visual states per step:
/// - Upcoming: circular outline with step number
/// - Active: filled primary circle with white step number + bold label
/// - Done: filled green circle with white check icon + green label
/// Connecting 1 px lines sit between steps. Steps are interactive buttons
/// with focus rings and tooltips when prerequisites are unmet.
class AegisStepper extends StatelessWidget {
  final List<AegisStepItem> steps;
  final int activeIndex;
  final ValueChanged<int>? onStepTap;
  final bool isDark;

  /// When `true`, only the active step shows its text label while inactive and
  /// completed steps show only their numbered badge + tooltip/semantics.
  /// When `null`, automatically collapses below 1000 px viewport width.
  final bool? collapseInactiveLabels;

  const AegisStepper({
    super.key,
    required this.steps,
    required this.activeIndex,
    this.onStepTap,
    this.isDark = false,
    this.collapseInactiveLabels,
  });

  @override
  Widget build(BuildContext context) {
    final double viewportWidth =
        MediaQuery.maybeSizeOf(context)?.width ?? 1280.0;
    final bool isCompact = collapseInactiveLabels ?? (viewportWidth < 1000.0);

    final List<Widget> children = [];
    for (int i = 0; i < steps.length; i++) {
      final step = steps[i];
      final bool isDone = i < activeIndex;
      final bool isActive = i == activeIndex;
      final bool showLabel = !isCompact || isActive;
      children.add(
        _StepButton(
          index: i,
          item: step,
          isDone: isDone,
          isActive: isActive,
          isDark: isDark,
          showLabel: showLabel,
          isCompact: isCompact,
          onTap: (step.enabled && !isActive && onStepTap != null)
              ? () => onStepTap!(i)
              : null,
        ),
      );
      if (i < steps.length - 1) {
        children.add(
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 10),
            child: Container(
              width: 32,
              height: 1,
              color: isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight,
            ),
          ),
        );
      }
    }

    return Semantics(
      label: 'Recovery steps',
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: children,
        ),
      ),
    );
  }
}

class _StepButton extends StatefulWidget {
  final int index;
  final AegisStepItem item;
  final bool isDone;
  final bool isActive;
  final bool isDark;
  final bool showLabel;
  final bool isCompact;
  final VoidCallback? onTap;

  const _StepButton({
    required this.index,
    required this.item,
    required this.isDone,
    required this.isActive,
    required this.isDark,
    required this.showLabel,
    required this.isCompact,
    this.onTap,
  });

  @override
  State<_StepButton> createState() => _StepButtonState();
}

class _StepButtonState extends State<_StepButton> {
  bool _hovered = false;
  bool _focused = false;

  @override
  Widget build(BuildContext context) {
    final Color primary =
        widget.isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;
    final Color success =
        widget.isDark ? SimpleTheme.successDark : SimpleTheme.successLight;
    final Color textPrimary = widget.isDark
        ? SimpleTheme.textPrimaryDark
        : SimpleTheme.textPrimaryLight;
    final Color textMuted =
        widget.isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;
    final Color border =
        widget.isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight;

    final Color badgeBg = widget.isDone
        ? success
        : (widget.isActive ? primary : Colors.transparent);
    final Color badgeBorder = widget.isDone
        ? success
        : (widget.isActive ? primary : border);
    final Color labelColor = widget.isDone
        ? success
        : (widget.isActive ? textPrimary : textMuted);

    Widget button = Semantics(
      button: true,
      enabled: widget.onTap != null,
      selected: widget.isActive,
      label: 'Step ${widget.index + 1}: ${widget.item.label}',
      child: FocusableActionDetector(
        enabled: widget.onTap != null,
        onShowHoverHighlight: (v) => setState(() => _hovered = v),
        onShowFocusHighlight: (v) => setState(() => _focused = v),
        mouseCursor: widget.onTap != null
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
          onTap: widget.onTap,
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
            decoration: BoxDecoration(
              color: _hovered && widget.onTap != null
                  ? (widget.isDark
                      ? SimpleTheme.selectedRowDark
                      : SimpleTheme.primaryTintLight)
                  : Colors.transparent,
              borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
              border: _focused
                  ? Border.all(color: primary, width: 2)
                  : Border.all(color: Colors.transparent, width: 2),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 22,
                  height: 22,
                  decoration: BoxDecoration(
                    color: badgeBg,
                    shape: BoxShape.circle,
                    border: Border.all(color: badgeBorder, width: 1.5),
                  ),
                  alignment: Alignment.center,
                  child: (widget.isDone && !widget.isCompact)
                      ? const Icon(
                          LucideIcons.check,
                          size: 13,
                          color: Colors.white,
                        )
                      : Text(
                          '${widget.index + 1}',
                          style: TextStyle(
                            fontFamily: SimpleTheme.fontFamily,
                            fontFamilyFallback: SimpleTheme.fontFallbacks,
                            fontSize: 11.5,
                            fontWeight: FontWeight.w600,
                            color: (widget.isActive || widget.isDone)
                                ? Colors.white
                                : textMuted,
                            height: 1.0,
                          ),
                        ),
                ),
                if (widget.showLabel) ...[
                  const SizedBox(width: 8),
                  Text(
                    widget.item.label,
                    style: TextStyle(
                      fontFamily: SimpleTheme.fontFamily,
                      fontFamilyFallback: SimpleTheme.fontFallbacks,
                      fontSize: 13,
                      fontWeight:
                          widget.isActive ? FontWeight.w600 : FontWeight.w500,
                      color: labelColor,
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );

    final String effectiveTooltip = (widget.item.tooltip != null &&
            widget.item.tooltip!.isNotEmpty)
        ? widget.item.tooltip!
        : (!widget.showLabel ? widget.item.label : '');

    if (effectiveTooltip.isNotEmpty) {
      button = Tooltip(
        message: effectiveTooltip,
        child: button,
      );
    }

    return button;
  }
}
