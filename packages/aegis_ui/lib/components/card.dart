import 'package:flutter/material.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Surface card with v3 12 px radius, 1 px border, and subtle shadow.
/// When [selected] is true, renders a 2 px primary outline.
class AegisCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry? padding;
  final bool selected;
  final bool isDark;
  final Color? backgroundColor;

  const AegisCard({
    super.key,
    required this.child,
    this.padding,
    this.selected = false,
    this.isDark = false,
    this.backgroundColor,
  });

  @override
  Widget build(BuildContext context) {
    final bool isHC = SimpleTheme.isHighContrast(context);
    final Color bg = backgroundColor ??
        (isHC
            ? SimpleTheme.surfaceHC
            : (isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight));
    final Color borderColor = selected
        ? (isHC
            ? SimpleTheme.primaryHC
            : (isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight))
        : (isHC
            ? SimpleTheme.borderHC
            : (isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight));

    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(AegisTokens.radiusCard),
        border: Border.all(
          color: borderColor,
          width: (selected || isHC)
              ? AegisTokens.selectedBorderWidth
              : AegisTokens.borderWidth,
        ),
        boxShadow: (isDark || isHC) ? null : AegisTokens.cardShadow,
      ),
      child: child,
    );
  }
}
