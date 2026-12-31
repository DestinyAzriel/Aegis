import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../models/forensic_models.dart';
import '../providers/forensic_providers.dart';
import 'hex_inspector.dart';

class PartitionVisualizer extends ConsumerWidget {
  final String devicePath;
  final PartitionMap partitionMap;
  final int totalSizeBytes;

  const PartitionVisualizer({
    super.key,
    required this.devicePath,
    required this.partitionMap,
    required this.totalSizeBytes,
  });

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (partitionMap.error != null) {
      return Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: ForensicTheme.accent.withValues(alpha: 0.1),
          borderRadius: BorderRadius.circular(4),
          border: Border.all(color: ForensicTheme.accent.withValues(alpha: 0.3)),
        ),
        child: Row(
          children: [
            const Icon(Icons.error_outline, color: ForensicTheme.accent, size: 16),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                'ACCESS DENIED: ${partitionMap.error}',
                style: const TextStyle(color: ForensicTheme.accent, fontSize: 10, fontWeight: FontWeight.bold),
              ),
            ),
          ],
        ),
      );
    }

    if (partitionMap.partitions.isEmpty) {
      return const Text('NO PARTITIONS DETECTED', style: TextStyle(color: ForensicTheme.textSecondary, fontSize: 10));
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text('TYPE: ${partitionMap.type}', style: const TextStyle(color: ForensicTheme.primary, fontSize: 9, fontWeight: FontWeight.bold, letterSpacing: 1)),
            Text('${partitionMap.partitions.length} VOLUMES', style: const TextStyle(color: ForensicTheme.textSecondary, fontSize: 9)),
          ],
        ),
        const SizedBox(height: 12),
        Container(
          height: 32,
          width: double.infinity,
          decoration: BoxDecoration(
            color: ForensicTheme.background,
            borderRadius: BorderRadius.circular(4),
            border: Border.all(color: ForensicTheme.border),
          ),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(3),
            child: Row(
              children: _buildSegments(),
            ),
          ),
        ),
        const SizedBox(height: 12),
        Column(
          children: partitionMap.partitions.map((p) => _buildLegendItem(context, ref, p)).toList(),
        ),
      ],
    );
  }

  List<Widget> _buildSegments() {
    final List<Widget> segments = [];
    int lastSector = 0;
    
    final sortedPartitions = List<PartitionEntry>.from(partitionMap.partitions)
      ..sort((a, b) => a.startSector.compareTo(b.startSector));

    for (final p in sortedPartitions) {
      if (p.startSector > lastSector) {
        final gapSectors = p.startSector - lastSector;
        final flex = (gapSectors * 512 / totalSizeBytes * 100).clamp(1, 100).toInt();
        if (flex > 0) {
          segments.add(Expanded(
            flex: flex,
            child: Container(color: Colors.transparent),
          ));
        }
      }

      final flex = (p.sizeSectors * 512 / totalSizeBytes * 100).clamp(1, 100).toInt();
      segments.add(Expanded(
        flex: flex,
        child: Container(
          decoration: BoxDecoration(
            color: _getPartitionColor(p.type).withValues(alpha: 0.7),
            border: Border(left: BorderSide(color: Colors.white.withValues(alpha: 0.2), width: 1)),
          ),
          child: Tooltip(
            message: '${p.type} (${p.sizeHuman})',
            child: const SizedBox.expand(),
          ),
        ),
      ));
      
      lastSector = p.startSector + p.sizeSectors;
    }

    final totalSectors = totalSizeBytes ~/ 512;
    if (totalSectors > lastSector) {
      segments.add(Expanded(
        flex: ((totalSectors - lastSector) * 512 / totalSizeBytes * 100).toInt(),
        child: Container(color: Colors.transparent),
      ));
    }

    return segments;
  }

  Widget _buildLegendItem(BuildContext context, WidgetRef ref, PartitionEntry p) {
    final color = _getPartitionColor(p.type);
    return Padding(
      padding: const EdgeInsets.only(bottom: 8.0),
      child: Row(
        children: [
          Container(width: 8, height: 8, decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(2))),
          const SizedBox(width: 12),
          Expanded(
            child: Row(
              children: [
                Text(p.type, style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.bold)),
                const SizedBox(width: 8),
                Text(p.sizeHuman, style: const TextStyle(color: ForensicTheme.textSecondary, fontSize: 10)),
                const SizedBox(width: 8),
                Text('LBA: ${p.startSector}', style: const TextStyle(color: ForensicTheme.textSecondary, fontSize: 9, fontFamily: 'JetBrains Mono')),
              ],
            ),
          ),
          InkWell(
            onTap: () => _handleInspectPartition(context, ref, p),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
              decoration: BoxDecoration(
                color: ForensicTheme.surface,
                borderRadius: BorderRadius.circular(4),
                border: Border.all(color: ForensicTheme.textSecondary.withValues(alpha: 0.3)),
              ),
              child: Row(
                children: const [
                  Icon(LucideIcons.search, color: ForensicTheme.textSecondary, size: 10),
                  SizedBox(width: 6),
                  Text('INSPECT', style: TextStyle(color: ForensicTheme.textSecondary, fontSize: 9, fontWeight: FontWeight.bold, letterSpacing: 1)),
                ],
              ),
            ),
          ),
          const SizedBox(width: 8),
          InkWell(
            onTap: () => _handleScanPartition(context, ref, p),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
              decoration: BoxDecoration(
                color: ForensicTheme.primary.withValues(alpha: 0.1),
                borderRadius: BorderRadius.circular(4),
                border: Border.all(color: ForensicTheme.primary.withValues(alpha: 0.3)),
              ),
              child: Row(
                children: const [
                  Icon(LucideIcons.play, color: ForensicTheme.primary, size: 10),
                  SizedBox(width: 6),
                  Text('SCAN', style: TextStyle(color: ForensicTheme.primary, fontSize: 9, fontWeight: FontWeight.bold, letterSpacing: 1)),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  void _handleScanPartition(BuildContext context, WidgetRef ref, PartitionEntry p) async {
    final api = ref.read(apiServiceProvider);
    
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text('Initializing targeted scan for partition at LBA ${p.startSector}...'),
      backgroundColor: ForensicTheme.primary,
    ));

    final result = await api.startScan(
      source: devicePath,
      startOffset: p.startSector * 512,
      endOffset: (p.startSector + p.sizeSectors) * 512,
      mode: 'deep',
    );

    if (result != null) {
      final jobId = result['job_id'] as String;
      final sessionId = result['session_id'] as String;
      ref.read(activeJobsProvider.notifier).trackJob(jobId, sessionId);
      
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text('Scan started: $jobId'),
          backgroundColor: ForensicTheme.success,
        ));
      }
    } else {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
          content: Text('Failed to initialize scan engine.'),
          backgroundColor: ForensicTheme.accent,
        ));
      }
    }
  }

  void _handleInspectPartition(BuildContext context, WidgetRef ref, PartitionEntry p) {
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: Colors.transparent,
        contentPadding: EdgeInsets.zero,
        insetPadding: const EdgeInsets.symmetric(horizontal: 40, vertical: 24),
        content: HexInspector(
          deviceId: devicePath.replaceFirst('\\\\.\\', ''), // Strip prefix for API
          initialOffset: p.startSector * 512,
        ),
      ),
    );
  }

  Color _getPartitionColor(String type) {
    final t = type.toLowerCase();
    if (t.contains('efi')) return Colors.blue;
    if (t.contains('ntfs') || t.contains('data') || t.contains('basic')) return ForensicTheme.primary;
    if (t.contains('recovery') || t.contains('msr')) return Colors.orange;
    if (t.contains('system')) return Colors.purple;
    return Colors.grey;
  }
}
