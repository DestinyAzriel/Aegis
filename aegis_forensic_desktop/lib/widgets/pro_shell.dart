import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../providers/pro_workspace_provider.dart';
import 'aegis_title_bar.dart';
import '../views/pro/pro_audit_view.dart';
import '../views/pro/pro_cases_view.dart';
import '../views/pro/pro_evidence_view.dart';
import '../views/pro/pro_live_scan_view.dart';
import '../views/pro/pro_reports_view.dart';
import '../views/pro/pro_timeline_view.dart';

/// Unified Professional Mode Shell matching the 4 forensic workspace mockups.
class ProShell extends ConsumerWidget {
  const ProShell({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final tab = ref.watch(proTabProvider);
    final ws = ref.watch(proWorkspaceProvider);
    final variant = ref.watch(proThemeVariantProvider);
    final colors = AegisTokens.professionalTokens(variant);

    return CallbackShortcuts(
      bindings: {
        const SingleActivator(LogicalKeyboardKey.keyK, control: true): () =>
            _openCommandPalette(context, ref),
        const SingleActivator(LogicalKeyboardKey.f1): () =>
            _openShortcutsHelp(context, colors),
      },
      child: Focus(
        autofocus: true,
        child: Scaffold(
          backgroundColor: colors.background,
          body: Column(
            children: [
              AegisTitleBar(
                isDark: variant != AegisThemeVariant.light,
                surfaceColor: colors.panel,
                borderColor: colors.border,
              ),
              _buildTabStrip(context, ref, ws, tab, colors, variant),
              if (ws.error != null && !ws.isDisconnected)
                _buildErrorBanner(ref, ws, colors),
              Expanded(child: _buildActiveView(tab)),
              _buildStatusBar(tab, ws, colors),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildTabStrip(
    BuildContext context,
    WidgetRef ref,
    ProWorkspaceState ws,
    ProTab activeTab,
    AegisColorTokens colors,
    AegisThemeVariant variant,
  ) {
    final activeCase = ws.activeCase;
    final caseLabel = activeCase != null
        ? 'Case ${activeCase['case_id']} · ${activeCase['title']}'
        : 'No case opened';
    final verStatus = ws.verificationResult?['status'] as String?;
    final tabs = <(ProTab, String)>[
      (ProTab.cases, 'Cases'),
      (ProTab.evidence, 'Evidence'),
      (ProTab.liveScan, 'Live scan'),
      (ProTab.timeline, 'Timeline'),
      (ProTab.audit, 'Audit'),
      (ProTab.reports, 'Reports'),
    ];

    return Container(
      height: AegisTokens.heightStepperRow,
      padding: const EdgeInsets.symmetric(horizontal: 16),
      decoration: BoxDecoration(
        color: colors.background,
        border: Border(bottom: BorderSide(color: colors.border)),
      ),
      child: Row(
        children: [
          Expanded(
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  for (final (t, label) in tabs)
                    InkWell(
                      onTap: () => ref.read(proTabProvider.notifier).state = t,
                      child: Container(
                        height: AegisTokens.heightStepperRow,
                        alignment: Alignment.center,
                        padding: const EdgeInsets.symmetric(horizontal: 14),
                        decoration: BoxDecoration(
                          border: Border(
                            bottom: BorderSide(
                              color: activeTab == t
                                  ? colors.primary
                                  : Colors.transparent,
                              width: 2,
                            ),
                          ),
                        ),
                        child: Text(
                          label,
                          style: ForensicTheme.uiText(
                            colors,
                            fontSize: 13,
                            fontWeight: activeTab == t
                                ? FontWeight.w600
                                : FontWeight.w400,
                            color: activeTab == t
                                ? colors.textPrimary
                                : colors.textMuted,
                          ),
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
          const SizedBox(width: 12),
          InkWell(
            onTap: () => ref.read(proTabProvider.notifier).state = ProTab.cases,
            borderRadius: BorderRadius.circular(4),
            child: Container(
              constraints: const BoxConstraints(maxWidth: 220),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              decoration: BoxDecoration(
                color: colors.panel,
                border: Border.all(color: colors.border),
                borderRadius: BorderRadius.circular(4),
              ),
              child: Text(
                caseLabel,
                overflow: TextOverflow.ellipsis,
                style: ForensicTheme.uiText(
                  colors,
                  fontSize: 12,
                  color: colors.textMuted,
                ),
              ),
            ),
          ),
          const SizedBox(width: 8),
          InkWell(
            onTap: () => _openCommandPalette(context, ref),
            borderRadius: BorderRadius.circular(4),
            child: Container(
              constraints: const BoxConstraints(maxWidth: 210),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
              decoration: BoxDecoration(
                color: colors.panel,
                border: Border.all(color: colors.border),
                borderRadius: BorderRadius.circular(4),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(LucideIcons.search, size: 13, color: colors.textMuted),
                  const SizedBox(width: 6),
                  Flexible(
                    child: Text(
                      'Search or run a command Ctrl+K',
                      overflow: TextOverflow.ellipsis,
                      style: ForensicTheme.uiText(
                        colors,
                        fontSize: 12,
                        color: colors.textMuted,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(width: 8),
          InkWell(
            onTap: () => ref.read(proTabProvider.notifier).state = ProTab.audit,
            child: StatusBadge(
              label: verStatus == 'VERIFIED'
                  ? 'Audit chain verified'
                  : (verStatus == 'TAMPERED'
                      ? 'Tamper detected'
                      : 'Audit not verified'),
              color: verStatus == 'VERIFIED'
                  ? colors.success
                  : (verStatus == 'TAMPERED' ? colors.danger : colors.textMuted),
            ),
          ),
          const SizedBox(width: 4),
          IconButton(
            tooltip: 'Switch theme (Dark / Light / High contrast)',
            icon: Icon(
              variant == AegisThemeVariant.light
                  ? LucideIcons.sun
                  : (variant == AegisThemeVariant.highContrast
                      ? LucideIcons.contrast
                      : LucideIcons.moon),
              size: 15,
              color: colors.textMuted,
            ),
            onPressed: () {
              final next = switch (variant) {
                AegisThemeVariant.dark => AegisThemeVariant.light,
                AegisThemeVariant.light => AegisThemeVariant.highContrast,
                AegisThemeVariant.highContrast => AegisThemeVariant.dark,
              };
              ref.read(proThemeVariantProvider.notifier).state = next;
            },
          ),
        ],
      ),
    );
  }

  Widget _buildErrorBanner(
    WidgetRef ref,
    ProWorkspaceState ws,
    AegisColorTokens colors,
  ) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      color: colors.danger.withValues(alpha: 0.14),
      child: Row(
        children: [
          Icon(LucideIcons.alertCircle, size: 15, color: colors.danger),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              ws.error!.message,
              style: ForensicTheme.uiText(colors, color: colors.danger, fontSize: 12.5),
            ),
          ),
          TextButton(
            onPressed: () {
              Clipboard.setData(ClipboardData(text: (ws.error!.technicalDetail ?? ws.error!.message)));
            },
            child: const Text('Copy details for support'),
          ),
        ],
      ),
    );
  }

  Widget _buildActiveView(ProTab tab) {
    return switch (tab) {
      ProTab.cases => const ProCasesView(),
      ProTab.evidence => const ProEvidenceView(),
      ProTab.liveScan => const ProLiveScanView(),
      ProTab.timeline => const ProTimelineView(),
      ProTab.audit => const ProAuditView(),
      ProTab.reports => const ProReportsView(),
    };
  }

  Widget _buildStatusBar(
    ProTab tab,
    ProWorkspaceState ws,
    AegisColorTokens colors,
  ) {
    String leftSummary;
    if (tab == ProTab.evidence) {
      leftSummary =
          '${ws.selectedArtifactIds.length} selected · showing ${ws.artifacts.length} of ${ws.totalArtifacts}';
    } else if (tab == ProTab.audit) {
      leftSummary = '${ws.auditEntries.length} audit entries';
    } else if (tab == ProTab.liveScan) {
      final scan = ws.activeCase?['scan_state'] as Map<String, dynamic>?;
      leftSummary = 'Scan ${scan?['status'] ?? 'idle'}';
    } else {
      leftSummary = ws.activeCase != null ? 'Case ${ws.activeCaseId}' : 'Ready';
    }

    return Container(
      constraints: const BoxConstraints(minHeight: 28),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
      decoration: BoxDecoration(
        color: colors.panel,
        border: Border(top: BorderSide(color: colors.border)),
      ),
      child: Row(
        children: [
          Expanded(
            child: Text(
              leftSummary,
              overflow: TextOverflow.ellipsis,
              style: ForensicTheme.uiText(colors, fontSize: 11.5, color: colors.textMuted),
            ),
          ),
          const SizedBox(width: 16),
          Text(
            'Source read-only',
            style: ForensicTheme.uiText(colors, fontSize: 11.5, color: colors.textMuted),
          ),
          const SizedBox(width: 18),
          Text(
            'Working offline · nothing leaves this computer',
            overflow: TextOverflow.ellipsis,
            style: ForensicTheme.uiText(colors, fontSize: 11.5, color: colors.textMuted),
          ),
        ],
      ),
    );
  }

  void _openCommandPalette(BuildContext context, WidgetRef ref) {
    showDialog<void>(
      context: context,
      builder: (ctx) => SimpleDialog(
        title: const Text('Command palette'),
        children: [
          SimpleDialogOption(
            onPressed: () {
              ref.read(proTabProvider.notifier).state = ProTab.cases;
              Navigator.pop(ctx);
            },
            child: const Text('Go to Cases'),
          ),
          SimpleDialogOption(
            onPressed: () {
              ref.read(proTabProvider.notifier).state = ProTab.evidence;
              Navigator.pop(ctx);
            },
            child: const Text('Go to Evidence workspace'),
          ),
          SimpleDialogOption(
            onPressed: () {
              ref.read(proTabProvider.notifier).state = ProTab.liveScan;
              Navigator.pop(ctx);
            },
            child: const Text('Go to Live scan console'),
          ),
          SimpleDialogOption(
            onPressed: () {
              ref.read(proTabProvider.notifier).state = ProTab.audit;
              Navigator.pop(ctx);
            },
            child: const Text('Go to Audit & verification'),
          ),
          SimpleDialogOption(
            onPressed: () {
              ref.read(proTabProvider.notifier).state = ProTab.reports;
              Navigator.pop(ctx);
            },
            child: const Text('Go to Report builder'),
          ),
        ],
      ),
    );
  }

  void _openShortcutsHelp(BuildContext context, AegisColorTokens colors) {
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Keyboard shortcuts'),
        content: const Text('Ctrl+K: Command palette\nF1: Keyboard shortcuts'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Close')),
        ],
      ),
    );
  }
}
