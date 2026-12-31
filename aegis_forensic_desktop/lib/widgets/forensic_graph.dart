import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../models/forensic_models.dart';

class ForensicGraph extends StatelessWidget {
  final List<ArtifactCluster> clusters;
  final bool isLoading;

  const ForensicGraph({
    super.key,
    required this.clusters,
    this.isLoading = false,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: ForensicTheme.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: ForensicTheme.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(LucideIcons.gitMerge, color: ForensicTheme.primary, size: 18),
              const SizedBox(width: 12),
              Text('AI-TPU DATA CLUSTERING', style: ForensicTheme.darkTheme.textTheme.labelLarge?.copyWith(
                letterSpacing: 1.5, color: ForensicTheme.textPrimary, fontSize: 11,
              )),
              const Spacer(),
              if (isLoading)
                const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2, color: ForensicTheme.primary)),
            ],
          ),
          const SizedBox(height: 24),
          if (clusters.isEmpty && !isLoading)
            const Center(
              child: Padding(
                padding: EdgeInsets.all(48.0),
                child: Text('NO CLUSTERS IDENTIFIED IN CURRENT SESSION', style: TextStyle(color: ForensicTheme.textSecondary, fontSize: 10, letterSpacing: 1)),
              ),
            )
          else
            SizedBox(
              height: 200,
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: clusters.map((c) => _buildClusterBar(context, c)).toList(),
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildClusterBar(BuildContext context, ArtifactCluster cluster) {
    final hexColor = cluster.color.replaceAll('#', '0xFF');
    final color = Color(int.parse(hexColor));

    return Expanded(
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8.0),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.end,
          children: [
            Tooltip(
              message: '${cluster.name}: ${cluster.count} items',
              child: Container(
                height: 150 * cluster.relevance,
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [color, color.withValues(alpha: 0.1)],
                  ),
                  borderRadius: const BorderRadius.vertical(top: Radius.circular(4)),
                  boxShadow: [
                    BoxShadow(color: color.withValues(alpha: 0.3), blurRadius: 8, offset: const Offset(0, -2)),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            Text(
              cluster.name.replaceAll('DATA_SEGMENT_', ''),
              style: const TextStyle(color: Colors.white, fontSize: 8, fontWeight: FontWeight.bold, letterSpacing: 1),
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 4),
            Text(
              '${(cluster.relevance * 100).toStringAsFixed(0)}% CONF',
              style: TextStyle(color: color, fontSize: 7, fontFamily: 'JetBrains Mono'),
            ),
          ],
        ),
      ),
    );
  }
}
