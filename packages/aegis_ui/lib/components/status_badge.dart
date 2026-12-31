import 'package:flutter/material.dart';
import '../theme/tokens.dart';

/// Shared pill badge for status, recoverability, and audit state.
class StatusBadge extends StatelessWidget {
  final String label;
  final Color color;
  final bool isPulse;
  final Color? backgroundColor;
  final double fontSize;

  const StatusBadge({
    super.key,
    required this.label,
    required this.color,
    this.isPulse = false,
    this.backgroundColor,
    this.fontSize = 11,
  });

  @override
  Widget build(BuildContext context) {
    final bg = backgroundColor ?? color.withValues(alpha: 0.12);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
        border: Border.all(color: color.withValues(alpha: 0.45)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (isPulse) ...[
            _PulseDot(color: color),
            const SizedBox(width: 6),
          ],
          Flexible(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontFamily: AegisTokens.uiFontFamily,
                fontFamilyFallback: AegisTokens.uiFontFallbacks,
                color: color,
                fontSize: fontSize,
                fontWeight: FontWeight.w600,
                height: 1.1,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Recoverability pill shared between Simple and Professional Modes.
/// Uses the exact same wording: Likely recoverable / Partly damaged / Probably lost.
class RecoverabilityBadge extends StatelessWidget {
  final String recoverability; // intact | partial | overwritten | unknown
  final double? overwrittenPercent;
  final bool isExperimental;
  final AegisColorTokens? tokens;

  const RecoverabilityBadge({
    super.key,
    required this.recoverability,
    this.overwrittenPercent,
    this.isExperimental = false,
    this.tokens,
  });

  @override
  Widget build(BuildContext context) {
    final t = tokens ?? AegisTokens.professionalDark;
    final String label;
    final Color color;

    switch (recoverability.toLowerCase()) {
      case 'intact':
      case 'likely_recoverable':
        label = 'Likely recoverable';
        color = t.success;
        break;
      case 'partial':
      case 'partly_damaged':
        final pct = overwrittenPercent != null
            ? ' · ${(overwrittenPercent! * 100).round()}%'
            : '';
        label = 'Partly damaged$pct';
        color = t.warning;
        break;
      default:
        label = 'Probably lost';
        color = t.textMuted;
        break;
    }

    return Wrap(
      spacing: 6,
      runSpacing: 4,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        StatusBadge(label: label, color: color),
        if (isExperimental) StatusBadge(label: 'Experimental', color: t.warning),
      ],
    );
  }
}

class _PulseDot extends StatefulWidget {
  final Color color;
  const _PulseDot({required this.color});

  @override
  State<_PulseDot> createState() => _PulseDotState();
}

class _PulseDotState extends State<_PulseDot>
    with SingleTickerProviderStateMixin {
  late AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 2),
    )..repeat();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, child) {
        return Container(
          width: 6,
          height: 6,
          decoration: BoxDecoration(
            color: widget.color,
            shape: BoxShape.circle,
            boxShadow: [
              BoxShadow(
                color: widget.color.withValues(alpha: 1 - _controller.value),
                blurRadius: 8 * _controller.value,
                spreadRadius: 4 * _controller.value,
              ),
            ],
          ),
        );
      },
    );
  }
}
