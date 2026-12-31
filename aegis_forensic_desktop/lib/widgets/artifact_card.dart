import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:lucide_icons/lucide_icons.dart';

class ArtifactCard extends StatelessWidget {
  final String filename;
  final String id;
  final String size;
  final double entropy;
  final int confidence;
  final String status;
  final Color statusColor;
  final IconData icon;
  final Color iconColor;
  final String? sha256;
  final bool isVerified;
  final VoidCallback? onDownload;
  final VoidCallback? onMore;

  const ArtifactCard({
    super.key,
    required this.filename,
    required this.id,
    required this.size,
    required this.entropy,
    required this.confidence,
    required this.status,
    required this.statusColor,
    required this.icon,
    required this.iconColor,
    this.sha256,
    this.isVerified = true,
    this.onDownload,
    this.onMore,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: const Color(0xFF121212),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: ForensicTheme.border, width: 1.5),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: iconColor.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: iconColor.withValues(alpha: 0.3)),
                ),
                child: Icon(icon, color: iconColor, size: 22),
              ),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                    decoration: BoxDecoration(
                      color: statusColor.withValues(alpha: 0.08),
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(color: statusColor.withValues(alpha: 0.5)),
                    ),
                    child: Text(
                      status.toUpperCase(),
                      style: GoogleFonts.jetBrainsMono(
                        color: statusColor,
                        fontSize: 9,
                        fontWeight: FontWeight.w900,
                        letterSpacing: 1.0,
                      ),
                    ),
                  ),
                  const SizedBox(width: 4),
                  InkWell(
                    onTap: onMore ?? () {},
                    borderRadius: BorderRadius.circular(12),
                    child: const Padding(
                      padding: EdgeInsets.all(4.0),
                      child: Icon(LucideIcons.moreVertical, color: ForensicTheme.textSecondary, size: 16),
                    ),
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 20),
          Text(
            filename.toUpperCase(),
            style: GoogleFonts.jetBrainsMono(color: Colors.white, fontSize: 13, fontWeight: FontWeight.w900, letterSpacing: 0.5),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
          const SizedBox(height: 6),
          Text(
            'ID: $id  ·  $size',
            style: GoogleFonts.jetBrainsMono(color: ForensicTheme.textSecondary, fontSize: 10),
          ),
          const Spacer(),
          Divider(color: ForensicTheme.border.withValues(alpha: 0.6), height: 24, thickness: 1),
          Row(
            children: [
              Expanded(
                child: _buildMetric('ENTROPY', entropy.toStringAsFixed(2), Colors.white),
              ),
              Expanded(
                child: _buildMetric('CONFIDENCE', '$confidence%', ForensicTheme.primary),
              ),
            ],
          ),
          const SizedBox(height: 20),
          Row(
            children: [
              Icon(LucideIcons.shieldCheck, color: ForensicTheme.primary, size: 14),
              const SizedBox(width: 8),
              Text(
                'VERIFIED INTEGRITY',
                style: GoogleFonts.inter(color: Colors.white.withValues(alpha: 0.8), fontSize: 10, fontWeight: FontWeight.bold, letterSpacing: 0.5),
              ),
              const Spacer(),
              InkWell(
                onTap: onDownload ?? () {},
                borderRadius: BorderRadius.circular(6),
                child: Container(
                  width: 32,
                  height: 32,
                  decoration: BoxDecoration(
                    color: ForensicTheme.primary.withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(6),
                    border: Border.all(color: ForensicTheme.primary.withValues(alpha: 0.3)),
                  ),
                  child: const Icon(LucideIcons.download, color: ForensicTheme.primary, size: 14),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildMetric(String label, String value, Color valueColor) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: GoogleFonts.jetBrainsMono(color: ForensicTheme.textSecondary, fontSize: 9, fontWeight: FontWeight.bold, letterSpacing: 1.0),
        ),
        const SizedBox(height: 6),
        Text(
          value,
          style: GoogleFonts.jetBrainsMono(color: valueColor, fontSize: 14, fontWeight: FontWeight.w900),
        ),
      ],
    );
  }
}
