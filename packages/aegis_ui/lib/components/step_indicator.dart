import 'package:flutter/material.dart';
import '../theme/tokens.dart';

/// Horizontal step indicator strip shared by guided flows.
class AegisStepIndicator extends StatelessWidget {
  final List<String> steps;
  final int activeIndex;
  final ValueChanged<int>? onStepTap;
  final AegisColorTokens? tokens;

  const AegisStepIndicator({
    super.key,
    required this.steps,
    required this.activeIndex,
    this.onStepTap,
    this.tokens,
  });

  @override
  Widget build(BuildContext context) {
    final t = tokens ?? AegisTokens.professionalLight;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        for (int i = 0; i < steps.length; i++) ...[
          if (i > 0)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 8),
              child: Icon(Icons.chevron_right, size: 16, color: t.textMuted),
            ),
          InkWell(
            onTap: (onStepTap != null && i < activeIndex)
                ? () => onStepTap!(i)
                : null,
            borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
              child: Text(
                '${i + 1}. ${steps[i]}',
                style: TextStyle(
                  fontFamily: AegisTokens.uiFontFamily,
                  fontFamilyFallback: AegisTokens.uiFontFallbacks,
                  fontSize: 13,
                  fontWeight:
                      i == activeIndex ? FontWeight.w600 : FontWeight.w400,
                  color: i <= activeIndex ? t.textPrimary : t.textMuted,
                ),
              ),
            ),
          ),
        ],
      ],
    );
  }
}
