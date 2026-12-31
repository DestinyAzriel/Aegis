import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../providers/pro_workspace_provider.dart';

/// Live Scan Console (Mockup 2): Tiled LOD SectorMapCanvas + Throughput + Pipeline + Latest finds.
class ProLiveScanView extends ConsumerStatefulWidget {
  const ProLiveScanView({super.key});

  @override
  ConsumerState<ProLiveScanView> createState() => _ProLiveScanViewState();
}

class _ProLiveScanViewState extends ConsumerState<ProLiveScanView> {
  int _zoom = 0;
  int? _hoveredTileIdx;

  @override
  Widget build(BuildContext context) {
    final ws = ref.watch(proWorkspaceProvider);
    final role = ref.watch(proRoleProvider);
    final variant = ref.watch(proThemeVariantProvider);
    final colors = AegisTokens.professionalTokens(variant);
    final isAuditor = role == ProRole.auditor;

    if (ws.isDisconnected) {
      return AegisEmptyState(
        icon: LucideIcons.wifiOff,
        title: 'Disconnected from scan engine',
        message: ws.error?.message ?? 'Reconnecting to the local Aegis Recover service...',
        actionLabel: 'Retry',
        onAction: () => ref.read(proWorkspaceProvider.notifier).loadCases(),
        isDark: variant != AegisThemeVariant.light,
      );
    }

    if (ws.activeCase == null) {
      return AegisEmptyState(
        icon: LucideIcons.activity,
        title: 'No active case',
        message: 'Open a case and attach an evidence source to run or monitor a forensic scan.',
        actionLabel: 'Open Cases',
        onAction: () => ref.read(proTabProvider.notifier).state = ProTab.cases,
        isDark: variant != AegisThemeVariant.light,
      );
    }

    final scan = (ws.activeCase?['scan_state'] as Map<String, dynamic>? ?? {});
    final progress = (scan['progress_percent'] as num?)?.toDouble() ?? 0.0;
    final status = scan['status'] as String? ?? 'idle';
    final elapsed = (scan['elapsed_s'] as num?)?.toDouble() ?? 0.0;
    final eta = (scan['eta_s'] as num?)?.toDouble() ?? 0.0;
    final sectors = (scan['sectors_scanned'] as num?)?.toInt() ?? 0;
    final artifactsFound = (scan['artifacts_found'] as num?)?.toInt() ?? 0;
    final readErrors = (scan['read_error_count'] as num?)?.toInt() ?? 0;
    final throughput = (scan['throughput_mb_s'] as num?)?.toDouble() ?? 0.0;
    final stages = (scan['stages'] as List<dynamic>? ?? []);
    final tiles = (ws.sectorMap?['tiles'] as List<dynamic>? ?? [])
        .cast<Map<String, dynamic>>();

    return Padding(
      padding: const EdgeInsets.all(14),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Left: Sector Map + Throughput Chart
          Expanded(
            flex: 3,
            child: Column(
              children: [
                // Sector Map Panel
                Expanded(
                  flex: 3,
                  child: Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: colors.panel,
                      border: Border.all(color: colors.border),
                      borderRadius: BorderRadius.circular(6),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Text(
                              'Sector map',
                              style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 13.5),
                            ),
                            const Spacer(),
                            IconButton(
                              tooltip: 'Zoom out',
                              icon: const Icon(LucideIcons.zoomOut, size: 15),
                              onPressed: _zoom > 0 && ws.primaryMediaId != null
                                  ? () {
                                      setState(() => _zoom--);
                                      ref.read(proWorkspaceProvider.notifier).loadSectorMap(
                                            ws.activeCaseId!,
                                            ws.primaryMediaId!,
                                            zoom: _zoom,
                                          );
                                    }
                                  : null,
                            ),
                            Text('LOD $_zoom',
                                style: ForensicTheme.monoText(colors, fontSize: 11.5, color: colors.textMuted)),
                            IconButton(
                              tooltip: 'Zoom in',
                              icon: const Icon(LucideIcons.zoomIn, size: 15),
                              onPressed: ws.primaryMediaId != null
                                  ? () {
                                      setState(() => _zoom++);
                                      ref.read(proWorkspaceProvider.notifier).loadSectorMap(
                                            ws.activeCaseId!,
                                            ws.primaryMediaId!,
                                            zoom: _zoom,
                                          );
                                    }
                                  : null,
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        Expanded(
                          child: tiles.isEmpty
                              ? Center(
                                  child: Text(
                                    'Attach a source image to view sector layout.',
                                    style: ForensicTheme.uiText(colors, color: colors.textMuted),
                                  ),
                                )
                              : LayoutBuilder(
                                  builder: (context, constraints) {
                                    return MouseRegion(
                                      onExit: (_) => setState(() => _hoveredTileIdx = null),
                                      onHover: (ev) {
                                        final cols = 16;
                                        final rows = (tiles.length / cols).ceil().clamp(1, 64);
                                        final c = ((ev.localPosition.dx / constraints.maxWidth) * cols)
                                            .floor()
                                            .clamp(0, cols - 1);
                                        final r = ((ev.localPosition.dy / constraints.maxHeight) * rows)
                                            .floor()
                                            .clamp(0, rows - 1);
                                        final idx = r * cols + c;
                                        setState(() {
                                          _hoveredTileIdx = idx < tiles.length ? idx : null;
                                        });
                                      },
                                      child: CustomPaint(
                                        size: Size(constraints.maxWidth, constraints.maxHeight),
                                        painter: _SectorMapPainter(
                                          tiles: tiles,
                                          colors: colors,
                                          hoveredIdx: _hoveredTileIdx,
                                        ),
                                      ),
                                    );
                                  },
                                ),
                        ),
                        const SizedBox(height: 10),
                        Row(
                          children: [
                            _legendDot(colors.success, 'artifacts', colors),
                            const SizedBox(width: 14),
                            _legendDot(colors.textMuted, 'scanned', colors),
                            const SizedBox(width: 14),
                            _legendDot(colors.border, 'not yet scanned', colors),
                            const SizedBox(width: 14),
                            _legendDot(colors.primary, 'partition start', colors),
                            const SizedBox(width: 14),
                            _legendDot(colors.danger, 'read errors ($readErrors)', colors),
                            const Spacer(),
                            if (_hoveredTileIdx != null && _hoveredTileIdx! < tiles.length)
                              Text(
                                'LBA ${tiles[_hoveredTileIdx!]['start_lba']}–${tiles[_hoveredTileIdx!]['end_lba']} · '
                                'artifacts: ${tiles[_hoveredTileIdx!]['artifact_density']}',
                                style: ForensicTheme.monoText(colors, fontSize: 11.5),
                              ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                // Throughput Chart Panel
                Expanded(
                  flex: 2,
                  child: Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: colors.panel,
                      border: Border.all(color: colors.border),
                      borderRadius: BorderRadius.circular(6),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Text(
                              'Throughput',
                              style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 13.5),
                            ),
                            const Spacer(),
                            Text(
                              throughput > 0 ? '${throughput.toStringAsFixed(1)} MB/s' : '—',
                              style: ForensicTheme.monoText(colors, fontSize: 12.5, color: colors.textMuted),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        Expanded(
                          child: CustomPaint(
                            size: Size.infinite,
                            painter: _ThroughputPainter(
                              throughput: throughput,
                              colors: colors,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 14),
          // Right: Progress + Pipeline + Latest finds
          SizedBox(
            width: 340,
            child: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  // Progress Card
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: colors.panel,
                      border: Border.all(color: colors.border),
                      borderRadius: BorderRadius.circular(6),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${progress.toStringAsFixed(1)}%',
                          style: ForensicTheme.monoText(colors, fontSize: 24, fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 8),
                        LinearProgressIndicator(
                          value: (progress / 100.0).clamp(0.0, 1.0),
                          backgroundColor: colors.border,
                          color: colors.primary,
                        ),
                        const SizedBox(height: 12),
                        _statRow(
                          'Elapsed',
                          elapsed < 0.05 && status == 'completed'
                              ? '< 0.1 s'
                              : '${elapsed.toStringAsFixed(1)} s',
                          colors,
                        ),
                        _statRow('Remaining', status == 'completed' ? '0 s' : '~${eta.toStringAsFixed(0)} s', colors),
                        _statRow('Sectors', AegisFormatters.formatCount(sectors), colors),
                        _statRow('Artifacts', AegisFormatters.formatCount(artifactsFound), colors),
                        const SizedBox(height: 12),
                        Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: [
                            OutlinedButton(
                              onPressed: isAuditor ||
                                      (status != 'running' && status != 'paused')
                                  ? null
                                  : () => ref.read(proWorkspaceProvider.notifier).controlScan(
                                        ws.activeCaseId!,
                                        status == 'paused' ? 'resume' : 'pause',
                                      ),
                              child: Text(status == 'paused' ? 'Resume' : 'Pause'),
                            ),
                            OutlinedButton(
                              onPressed: isAuditor ||
                                      (status != 'running' && status != 'paused')
                                  ? null
                                  : () => ref.read(proWorkspaceProvider.notifier).controlScan(
                                        ws.activeCaseId!,
                                        'stop',
                                      ),
                              child: const Text('Stop'),
                            ),
                            if (ws.primaryMediaId != null)
                              FilledButton(
                                onPressed: isAuditor || status == 'running'
                                    ? null
                                    : () => ref
                                        .read(proWorkspaceProvider.notifier)
                                        .startScan(ws.activeCaseId!),
                                child: const Text('Run scan'),
                              ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                  // Pipeline Stages
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: colors.panel,
                      border: Border.all(color: colors.border),
                      borderRadius: BorderRadius.circular(6),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Pipeline',
                            style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 13.5)),
                        const SizedBox(height: 8),
                        for (final st in stages)
                          Padding(
                            padding: const EdgeInsets.symmetric(vertical: 4),
                            child: Row(
                              children: [
                                Icon(
                                  (st as Map)['state'] == 'done'
                                      ? LucideIcons.check
                                      : LucideIcons.circle,
                                  size: 13,
                                  color: st['state'] == 'done' ? colors.success : colors.textMuted,
                                ),
                                const SizedBox(width: 8),
                                Expanded(
                                  child: Text('${st['name']}', style: ForensicTheme.uiText(colors)),
                                ),
                                Text(
                                  '${st['state']}',
                                  style: ForensicTheme.monoText(colors, fontSize: 11.5, color: colors.textMuted),
                                ),
                              ],
                            ),
                          ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                  // Latest finds
                  Container(
                    height: 180,
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: colors.panel,
                      border: Border.all(color: colors.border),
                      borderRadius: BorderRadius.circular(6),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Latest finds',
                            style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 13.5)),
                        const SizedBox(height: 8),
                        Expanded(
                          child: ws.artifacts.isEmpty
                              ? Center(
                                  child: Text(
                                    'No finds recorded yet.',
                                    style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12),
                                  ),
                                )
                              : ListView.builder(
                                  itemCount: ws.artifacts.length.clamp(0, 20),
                                  itemBuilder: (context, idx) {
                                    final a = ws.artifacts[idx];
                                    return Padding(
                                      padding: const EdgeInsets.symmetric(vertical: 4),
                                      child: Row(
                                        children: [
                                          Expanded(
                                            child: Text(
                                              a['name'] as String? ?? '',
                                              overflow: TextOverflow.ellipsis,
                                              style: ForensicTheme.uiText(colors, fontSize: 12.5),
                                            ),
                                          ),
                                          const SizedBox(width: 6),
                                          StatusBadge(
                                            label: a['file_type'] as String? ?? 'BIN',
                                            color: colors.success,
                                          ),
                                          const SizedBox(width: 8),
                                          Text(
                                            AegisFormatters.formatBytes(
                                                (a['size_bytes'] as num?)?.toInt() ?? 0),
                                            style: ForensicTheme.monoText(
                                                colors, fontSize: 11.5, color: colors.textMuted),
                                          ),
                                        ],
                                      ),
                                    );
                                  },
                                ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _statRow(String label, String val, AegisColorTokens colors) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(
        children: [
          Expanded(child: Text(label, style: ForensicTheme.uiText(colors, color: colors.textMuted))),
          Text(val, style: ForensicTheme.monoText(colors, fontSize: 12)),
        ],
      ),
    );
  }

  Widget _legendDot(Color c, String label, AegisColorTokens colors) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(width: 9, height: 9, decoration: BoxDecoration(color: c, borderRadius: BorderRadius.circular(2))),
        const SizedBox(width: 5),
        Text(label, style: ForensicTheme.uiText(colors, fontSize: 11.5, color: colors.textMuted)),
      ],
    );
  }
}

class _SectorMapPainter extends CustomPainter {
  final List<Map<String, dynamic>> tiles;
  final AegisColorTokens colors;
  final int? hoveredIdx;

  _SectorMapPainter({
    required this.tiles,
    required this.colors,
    required this.hoveredIdx,
  });

  @override
  void paint(Canvas canvas, Size size) {
    const cols = 16;
    final rows = (tiles.length / cols).ceil().clamp(1, 64);
    final cellW = size.width / cols;
    final cellH = size.height / rows;
    final gap = 2.0;

    for (int i = 0; i < tiles.length; i++) {
      final t = tiles[i];
      final r = i ~/ cols;
      final c = i % cols;
      final rect = Rect.fromLTWH(
        c * cellW + gap / 2,
        r * cellH + gap / 2,
        (cellW - gap).clamp(1, double.infinity),
        (cellH - gap).clamp(1, double.infinity),
      );
      final readErr = (t['read_errors'] as num?)?.toInt() ?? 0;
      final partBound = (t['partition_boundaries'] as num?)?.toInt() ?? 0;
      final artDensity = (t['artifact_density'] as num?)?.toInt() ?? 0;
      final scanned = (t['scanned'] as num?)?.toInt() ?? 0;

      Color fill;
      if (readErr > 0) {
        fill = colors.danger;
      } else if (partBound > 0) {
        fill = colors.primary;
      } else if (artDensity > 0) {
        fill = colors.success;
      } else if (scanned > 0) {
        fill = colors.textMuted.withValues(alpha: 0.45);
      } else {
        fill = colors.border;
      }

      canvas.drawRRect(
        RRect.fromRectAndRadius(rect, const Radius.circular(2)),
        Paint()..color = fill,
      );
      if (hoveredIdx == i) {
        canvas.drawRRect(
          RRect.fromRectAndRadius(rect, const Radius.circular(2)),
          Paint()
            ..color = colors.textPrimary
            ..style = PaintingStyle.stroke
            ..strokeWidth = 1.5,
        );
      }
    }
  }

  @override
  bool shouldRepaint(covariant _SectorMapPainter old) =>
      old.tiles != tiles || old.hoveredIdx != hoveredIdx || old.colors != colors;
}

class _ThroughputPainter extends CustomPainter {
  final double throughput;
  final AegisColorTokens colors;

  _ThroughputPainter({required this.throughput, required this.colors});

  @override
  void paint(Canvas canvas, Size size) {
    final linePaint = Paint()
      ..color = colors.primary
      ..strokeWidth = 2.0
      ..style = PaintingStyle.stroke;

    final path = Path();
    final y = throughput > 0 ? size.height * 0.4 : size.height * 0.85;
    path.moveTo(0, y);
    path.lineTo(size.width, y);
    canvas.drawPath(path, linePaint);
  }

  @override
  bool shouldRepaint(covariant _ThroughputPainter old) =>
      old.throughput != throughput || old.colors != colors;
}

