import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Visual emphasis variant for [AegisInfoRow].
enum AegisInfoVariant { neutral, info, warning }

/// Single compact notice row (e.g., SSD / TRIM notice on Choose screen or
/// destination low-space notice on the Recover step).
///
/// Supports an optional interactive link ([linkLabel]) that toggles a calm,
/// plain-language [expandedBody] explanation inline.
class AegisInfoRow extends StatefulWidget {
  final String message;
  final IconData icon;
  final bool isWarning;
  final AegisInfoVariant? variant;
  final String? linkLabel;
  final String? expandedBody;
  final bool initiallyExpanded;
  final bool isDark;

  const AegisInfoRow({
    super.key,
    required this.message,
    this.icon = LucideIcons.info,
    this.isWarning = true,
    this.variant,
    this.linkLabel,
    this.expandedBody,
    this.initiallyExpanded = false,
    this.isDark = false,
  });

  @override
  State<AegisInfoRow> createState() => _AegisInfoRowState();
}

class _AegisInfoRowState extends State<AegisInfoRow> {
  late bool _expanded = widget.initiallyExpanded;

  @override
  Widget build(BuildContext context) {
    final AegisInfoVariant effectiveVariant = widget.variant ??
        (widget.isWarning ? AegisInfoVariant.warning : AegisInfoVariant.info);

    final ColorScheme scheme = Theme.of(context).colorScheme;
    final bool isHighContrast =
        widget.isDark && scheme.outline == SimpleTheme.borderHC;

    final Color bg;
    final Color borderColor;
    final Color iconFg;
    final Color textColor;
    final Color linkColor;

    switch (effectiveVariant) {
      case AegisInfoVariant.neutral:
        bg = isHighContrast
            ? SimpleTheme.surfaceHC
            : (widget.isDark
                ? SimpleTheme.surfaceDark
                : SimpleTheme.surfaceLight);
        borderColor = isHighContrast
            ? SimpleTheme.borderHC
            : (widget.isDark
                ? SimpleTheme.borderDark
                : SimpleTheme.borderLight);
        iconFg = isHighContrast
            ? SimpleTheme.textMutedHC
            : (widget.isDark
                ? SimpleTheme.textMutedDark
                : SimpleTheme.textMutedLight);
        textColor = isHighContrast
            ? SimpleTheme.textPrimaryHC
            : (widget.isDark
                ? SimpleTheme.textPrimaryDark
                : SimpleTheme.textPrimaryLight);
        linkColor = isHighContrast
            ? SimpleTheme.primaryHC
            : (widget.isDark
                ? SimpleTheme.primaryDark
                : SimpleTheme.primaryLight);
      case AegisInfoVariant.warning:
        bg = isHighContrast
            ? SimpleTheme.surfaceHC
            : (widget.isDark
                ? SimpleTheme.warningTintDark
                : SimpleTheme.warningTintLight);
        iconFg = isHighContrast
            ? SimpleTheme.warningHC
            : (widget.isDark
                ? SimpleTheme.warningDark
                : SimpleTheme.warningLight);
        borderColor =
            isHighContrast ? SimpleTheme.warningHC : iconFg.withValues(alpha: 0.25);
        textColor = isHighContrast
            ? SimpleTheme.textPrimaryHC
            : (widget.isDark
                ? SimpleTheme.textPrimaryDark
                : SimpleTheme.textPrimaryLight);
        linkColor = iconFg;
      case AegisInfoVariant.info:
        bg = isHighContrast
            ? SimpleTheme.surfaceHC
            : (widget.isDark
                ? SimpleTheme.primaryTintDark
                : SimpleTheme.primaryTintLight);
        iconFg = isHighContrast
            ? SimpleTheme.primaryHC
            : (widget.isDark
                ? SimpleTheme.primaryDark
                : SimpleTheme.primaryLight);
        borderColor =
            isHighContrast ? SimpleTheme.primaryHC : iconFg.withValues(alpha: 0.25);
        textColor = isHighContrast
            ? SimpleTheme.textPrimaryHC
            : (widget.isDark
                ? SimpleTheme.textPrimaryDark
                : SimpleTheme.textPrimaryLight);
        linkColor = iconFg;
    }

    final bool hasDisclosure =
        widget.linkLabel != null && widget.expandedBody != null;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
        border: Border.all(color: borderColor),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsets.only(top: 2),
                child: Icon(widget.icon, size: 16, color: iconFg),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    Text(
                      widget.message,
                      style: TextStyle(
                        fontFamily: SimpleTheme.fontFamily,
                        fontFamilyFallback: SimpleTheme.fontFallbacks,
                        fontSize: 13,
                        color: textColor,
                        height: 1.35,
                      ),
                    ),
                    if (hasDisclosure)
                      Semantics(
                        button: true,
                        toggled: _expanded,
                        label: widget.linkLabel!,
                        child: InkWell(
                          onTap: () => setState(() => _expanded = !_expanded),
                          borderRadius: BorderRadius.circular(4),
                          child: Padding(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 4,
                              vertical: 2,
                            ),
                            child: Text(
                              widget.linkLabel!,
                              style: TextStyle(
                                fontFamily: SimpleTheme.fontFamily,
                                fontFamilyFallback: SimpleTheme.fontFallbacks,
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: linkColor,
                                decoration: TextDecoration.underline,
                                decorationColor: linkColor,
                              ),
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
            ],
          ),
          if (hasDisclosure && _expanded) ...[
            const SizedBox(height: 10),
            Divider(
              height: 1,
              color: isHighContrast
                  ? SimpleTheme.borderHC
                  : (widget.isDark
                      ? SimpleTheme.dividerDark
                      : SimpleTheme.dividerLight),
            ),
            const SizedBox(height: 10),
            Padding(
              padding: const EdgeInsets.only(left: 26),
              child: Text(
                widget.expandedBody!,
                style: TextStyle(
                  fontFamily: SimpleTheme.fontFamily,
                  fontFamilyFallback: SimpleTheme.fontFallbacks,
                  fontSize: 12.5,
                  color: isHighContrast
                      ? SimpleTheme.textMutedHC
                      : (widget.isDark
                          ? SimpleTheme.textMutedDark
                          : SimpleTheme.textMutedLight),
                  height: 1.4,
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
