import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../providers/pro_workspace_provider.dart';

/// Timeline Tab: MACB ($SI/$FN) and USN events with filter and click-through.
class ProTimelineView extends ConsumerStatefulWidget {
  const ProTimelineView({super.key});

  @override
  ConsumerState<ProTimelineView> createState() => _ProTimelineViewState();
}

class _ProTimelineViewState extends ConsumerState<ProTimelineView> {
  final _searchCtrl = TextEditingController();
  String? _eventType;

  @override
  void initState() {
    super.initState();
    Future.microtask(() {
      final cid = ref.read(proWorkspaceProvider).activeCaseId;
      if (cid != null) {
        ref.read(proWorkspaceProvider.notifier).loadTimeline(cid);
      }
    });
  }

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final ws = ref.watch(proWorkspaceProvider);
    final variant = ref.watch(proThemeVariantProvider);
    final colors = AegisTokens.professionalTokens(variant);

    if (ws.isDisconnected) {
      return AegisEmptyState(
        icon: LucideIcons.wifiOff,
        title: 'Disconnected',
        message: ws.error?.message ?? 'Reconnect to load timeline events.',
        isDark: variant != AegisThemeVariant.light,
      );
    }

    if (ws.activeCase == null) {
      return AegisEmptyState(
        icon: LucideIcons.clock,
        title: 'No case opened',
        message: 'Open a case and run a scan to inspect MACB and USN timeline events.',
        actionLabel: 'Open Cases',
        onAction: () => ref.read(proTabProvider.notifier).state = ProTab.cases,
        isDark: variant != AegisThemeVariant.light,
      );
    }

    return Padding(
      padding: const EdgeInsets.all(14),
      child: Container(
        decoration: BoxDecoration(
          color: colors.panel,
          border: Border.all(color: colors.border),
          borderRadius: BorderRadius.circular(6),
        ),
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  Text('Filesystem & USN Timeline',
                      style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 14)),
                  const SizedBox(width: 16),
                  SizedBox(
                    width: 240,
                    height: 30,
                    child: TextField(
                      controller: _searchCtrl,
                      style: ForensicTheme.uiText(colors, fontSize: 12.5),
                      decoration: const InputDecoration(
                        hintText: 'Filter path or filename',
                        prefixIcon: Icon(LucideIcons.search, size: 14),
                      ),
                      onSubmitted: (_) => ref
                          .read(proWorkspaceProvider.notifier)
                          .loadTimeline(ws.activeCaseId!, eventType: _eventType, search: _searchCtrl.text.trim()),
                    ),
                  ),
                  const Spacer(),
                  OutlinedButton.icon(
                    onPressed: () => ref
                        .read(proWorkspaceProvider.notifier)
                        .loadTimeline(ws.activeCaseId!, eventType: _eventType, search: _searchCtrl.text.trim()),
                    icon: const Icon(LucideIcons.refreshCw, size: 14),
                    label: const Text('Refresh'),
                  ),
                ],
              ),
            ),
            Divider(height: 1, color: colors.border),
            Expanded(
              child: ws.timelineEvents.isEmpty
                  ? AegisEmptyState(
                      icon: LucideIcons.clock,
                      title: 'No timeline events',
                      message: 'Timeline events populate after scanning a filesystem.',
                      isDark: variant != AegisThemeVariant.light,
                    )
                  : ListView.separated(
                      itemCount: ws.timelineEvents.length,
                      separatorBuilder: (_, __) => Divider(height: 1, color: colors.border),
                      itemBuilder: (context, idx) {
                        final ev = ws.timelineEvents[idx];
                        return ListTile(
                          dense: true,
                          onTap: () {
                            final aid = ev['artifact_id'] as String?;
                            if (aid != null) {
                              ref.read(proWorkspaceProvider.notifier).inspectArtifact(ws.activeCaseId!, aid);
                              ref.read(proTabProvider.notifier).state = ProTab.evidence;
                            }
                          },
                          leading: Text(
                            ev['timestamp'] as String? ?? '',
                            style: ForensicTheme.monoText(colors, fontSize: 11.5, color: colors.textMuted),
                          ),
                          title: Text(
                            ev['file_name'] as String? ?? '',
                            style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w500),
                          ),
                          subtitle: Text(
                            '${ev['event_type'] ?? ''} · ${ev['source'] ?? ''} · ${ev['path'] ?? ''}',
                            style: ForensicTheme.monoText(colors, fontSize: 11, color: colors.textMuted),
                          ),
                          trailing: const Icon(LucideIcons.arrowRight, size: 14),
                        );
                      },
                    ),
            ),
          ],
        ),
      ),
    );
  }
}

