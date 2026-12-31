import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';

class TelemetryCard extends StatelessWidget {
  final String label;
  final String value;
  final String subtext;
  final IconData icon;
  final Color? color;
  final String? trend;
  final bool isTrendPositive;

  const TelemetryCard({
    super.key,
    required this.label,
    required this.value,
    required this.subtext,
    required this.icon,
    this.color,
    this.trend,
    this.isTrendPositive = true,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: ForensicTheme.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: ForensicTheme.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                label,
                style: const TextStyle(
                  color: ForensicTheme.textSecondary,
                  fontFamily: 'Inter',
                  fontSize: 13,
                  fontWeight: FontWeight.w500,
                ),
              ),
              Icon(icon, color: color ?? ForensicTheme.primary, size: 22),
            ],
          ),
          const SizedBox(height: 12),
          Text(
            value,
            style: const TextStyle(
              color: Colors.white,
              fontFamily: 'Inter',
              fontSize: 26,
              fontWeight: FontWeight.w800,
              letterSpacing: -0.5,
            ),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              if (trend != null) ...[
                Text(
                  trend!,
                  style: TextStyle(
                    color: isTrendPositive ? ForensicTheme.success : ForensicTheme.accent,
                    fontFamily: 'Inter',
                    fontSize: 11,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(width: 4),
              ],
              Text(
                subtext,
                style: const TextStyle(
                  color: ForensicTheme.textSecondary,
                  fontFamily: 'Inter',
                  fontSize: 11,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
