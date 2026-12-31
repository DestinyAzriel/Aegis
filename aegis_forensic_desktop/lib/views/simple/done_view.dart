import 'dart:io';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../providers/simple_recovery_providers.dart';

/// Screen 3 of Simple Mode (v3): Recover summary.
///
/// Renders strictly from the backend's per-file restore result (`restoreResultsProvider`).
/// Supports `allOk`, `someFailed`, `allFailed`, and `cancelled` variants.
class DoneView extends ConsumerStatefulWidget {
  const DoneView({super.key});

  @override
  ConsumerState<DoneView> createState() => _DoneViewState();
}

class _DoneViewState extends ConsumerState<DoneView> {
  bool _savingScan = false;
  String? _savedScanMessage;

  Future<void> _openFolder(String folderPath) async {
    try {
      if (Platform.isWindows) {
        await Process.run('explorer.exe', [folderPath]);
      } else if (Platform.isMacOS) {
        await Process.run('open', [folderPath]);
      } else {
        await Process.run('xdg-open', [folderPath]);
      }
    } catch (_) {}
  }

  Future<void> _saveScanResults() async {
    final recId = ref.read(activeRecoveryIdProvider);
    if (recId == null) return;
    setState(() => _savingScan = true);
    try {
      final api = ref.read(apiServiceProvider);
      final resp = await api.client.post('/api/recoveries/$recId/save');
      final data = resp.data as Map<String, dynamic>;
      final savedPath = data['saved_path'] as String? ?? 'Saved';
      if (!mounted) return;
      setState(() => _savedScanMessage = 'Scan saved: $savedPath');
    } catch (_) {
      if (!mounted) return;
      setState(() => _savedScanMessage = 'Could not save scan results.');
    } finally {
      if (mounted) setState(() => _savingScan = false);
    }
  }

  void _showFailedReasons(
    BuildContext context,
    List<Map<String, dynamic>> failedItems,
    bool isDark,
  ) {
    showDialog<void>(
      context: context,
      builder: (ctx) => AegisDialog(
        title: 'Why some files could not be recovered',
        isDark: isDark,
        confirmLabel: 'Close',
        onConfirm: () => Navigator.of(ctx).pop(),
        content: ConstrainedBox(
          constraints: const BoxConstraints(maxHeight: 260),
          child: ListView.separated(
            shrinkWrap: true,
            itemCount: failedItems.length,
            separatorBuilder: (_, _) => const SizedBox(height: 8),
            itemBuilder: (_, idx) {
              final item = failedItems[idx];
              final name = item['original_name']?.toString() ??
                  item['display_name']?.toString() ??
                  item['item_id']?.toString() ??
                  'File';
              final reason = item['reason']?.toString() ??
                  item['error']?.toString() ??
                  'Data was overwritten or unreadable.';
              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    name,
                    style: SimpleTheme.body(
                      context,
                      isDark: isDark,
                      weight: FontWeight.w600,
                    ),
                  ),
                  Text(
                    reason,
                    style: SimpleTheme.caption(context, isDark: isDark),
                  ),
                ],
              );
            },
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final data = ref.watch(restoreResultsProvider) ?? const <String, dynamic>{};

    final int recoveredCount = data['recovered_count'] as int? ?? 0;
    final int damagedCount = data['damaged_count'] as int? ?? 0;
    final int failedCount = data['failed_count'] as int? ?? 0;
    final bool cancelled = data['cancelled'] as bool? ?? false;

    if (data.isEmpty ||
        (recoveredCount == 0 &&
            damagedCount == 0 &&
            failedCount == 0 &&
            !cancelled)) {
      return AegisEmptyState(
        icon: LucideIcons.folderOpen,
        title: 'No files were restored',
        message:
            'Select files from the scan results and choose a destination folder to recover them.',
        actionLabel: 'Back to scan results',
        onAction: () =>
            ref.read(simpleStepProvider.notifier).state = SimpleStep.scanAndReview,
        isDark: isDark,
      );
    }
    final int totalSaved = recoveredCount + damagedCount;
    final String destination =
        data['destination'] as String? ??
        ref.watch(destinationPathProvider) ??
        r'D:\Recovered';
    final String? reportPath = data['report_path'] as String?;
    final List<Map<String, dynamic>> rawResults =
        (data['results'] as List<dynamic>?)
                ?.map((e) => Map<String, dynamic>.from(e as Map))
                .toList() ??
            const [];
    final failedItems = rawResults
        .where((r) => r['status'] == 'failed' || r['error'] != null)
        .toList();

    final String dateStr = DateFormat('dd MMM yyyy').format(DateTime.now());

    final bool allFailed = !cancelled && totalSaved == 0 && failedCount > 0;
    final IconData heroIcon = cancelled
        ? LucideIcons.x
        : (allFailed
            ? LucideIcons.alertTriangle
            : LucideIcons.check);
    final Color heroBg = cancelled
        ? (isDark ? SimpleTheme.borderDark : SimpleTheme.neutralChipTintLight)
        : (allFailed
            ? (isDark
                ? SimpleTheme.warningTintDark
                : SimpleTheme.warningTintLight)
            : (isDark
                ? SimpleTheme.successTintDark
                : SimpleTheme.successTintLight));
    final Color heroFg = cancelled
        ? (isDark
            ? SimpleTheme.textMutedDark
            : SimpleTheme.neutralChipTextLight)
        : (allFailed
            ? (isDark ? SimpleTheme.warningDark : SimpleTheme.warningLight)
            : (isDark ? SimpleTheme.successDark : SimpleTheme.successLight));

    final String headline = cancelled
        ? 'Recovery cancelled'
        : (allFailed
            ? 'Could not recover selected files'
            : '$totalSaved ${totalSaved == 1 ? 'file' : 'files'} recovered');

    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(28),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 660),
          child: AegisCard(
            isDark: isDark,
            padding: const EdgeInsets.symmetric(horizontal: 36, vertical: 36),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 56,
                  height: 56,
                  decoration: BoxDecoration(
                    color: heroBg,
                    shape: BoxShape.circle,
                  ),
                  alignment: Alignment.center,
                  child: Icon(heroIcon, size: 26, color: heroFg),
                ),
                const SizedBox(height: 18),
                Text(
                  headline,
                  style: SimpleTheme.pageTitle(context, isDark: isDark)
                      .copyWith(fontSize: 26),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 6),
                Text(
                  'Saved to $destination · $dateStr',
                  style: SimpleTheme.caption(context, isDark: isDark),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 2),
                Text(
                  'Your original drive was not changed.',
                  style: SimpleTheme.caption(context, isDark: isDark),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 24),
                AegisResultSummary(
                  fullyRecovered: recoveredCount,
                  recoveredButDamaged: damagedCount,
                  couldNotRecover: failedCount,
                  onSeeWhy: failedCount > 0
                      ? () => _showFailedReasons(context, failedItems, isDark)
                      : null,
                  isDark: isDark,
                ),
                const SizedBox(height: 24),
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  alignment: WrapAlignment.center,
                  children: [
                    AegisPrimaryButton(
                      label: 'Open folder',
                      onPressed: () => _openFolder(destination),
                      isDark: isDark,
                    ),
                    AegisSecondaryButton(
                      label: 'Recover more',
                      onPressed: () {
                        ref.read(simpleStepProvider.notifier).state =
                            SimpleStep.scanAndReview;
                      },
                      isDark: isDark,
                    ),
                    AegisSecondaryButton(
                      label: 'Save scan results',
                      loading: _savingScan,
                      onPressed: _saveScanResults,
                      isDark: isDark,
                    ),
                  ],
                ),
                if (_savedScanMessage != null) ...[
                  const SizedBox(height: 12),
                  Text(
                    _savedScanMessage!,
                    style: SimpleTheme.caption(context, isDark: isDark),
                  ),
                ],
                if (reportPath != null && reportPath.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  InkWell(
                    onTap: () => _openFolder(File(reportPath).parent.path),
                    child: Text(
                      'Save a verification report',
                      style: TextStyle(
                        fontFamily: SimpleTheme.fontFamily,
                        fontFamilyFallback: SimpleTheme.fontFallbacks,
                        fontSize: 13,
                        fontWeight: FontWeight.w500,
                        color: isDark
                            ? SimpleTheme.primaryDark
                            : SimpleTheme.primaryLight,
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
