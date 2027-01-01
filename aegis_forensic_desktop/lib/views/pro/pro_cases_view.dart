import 'package:aegis_ui/aegis_ui.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../providers/forensic_providers.dart' show apiServiceProvider;
import '../../providers/pro_workspace_provider.dart';

/// Case Home view: create, open, switch, and attach read-only evidence sources.
class ProCasesView extends ConsumerStatefulWidget {
  const ProCasesView({super.key});

  @override
  ConsumerState<ProCasesView> createState() => _ProCasesViewState();
}

class _ProCasesViewState extends ConsumerState<ProCasesView> {
  final _titleCtrl = TextEditingController();
  final _examinerCtrl = TextEditingController();
  final _orgCtrl = TextEditingController();
  final _sourceCtrl = TextEditingController();
  bool _isElevating = false;
  String? _elevationMsg;

  Future<void> _pickImageFile() async {
    final res = await FilePicker.platform.pickFiles(
      dialogTitle: 'Select forensic disk image',
      type: FileType.custom,
      allowedExtensions: const ['img', 'dd', 'raw', 'iso', 'e01', 'vhd', 'vhdx'],
    );
    final p = res?.files.single.path;
    if (p != null && p.isNotEmpty) {
      setState(() => _sourceCtrl.text = p);
    }
  }

  Future<void> _requestElevation() async {
    if (_isElevating) return;
    setState(() {
      _isElevating = true;
      _elevationMsg = 'Restarting Aegis with full drive access...';
    });
    try {
      final api = ref.read(apiServiceProvider);
      final resp = await api.requestElevation();
      final status = resp['status'] as String? ?? '';
      if (!mounted) return;
      if (status == 'already_elevated') {
        setState(() {
          _isElevating = false;
          _elevationMsg = 'Full drive access is already enabled.';
        });
        return;
      }
      if (status == 'cancelled') {
        setState(() {
          _isElevating = false;
          _elevationMsg = resp['message'] as String? ?? 'Permission was not granted.';
        });
        return;
      }
      final ready = await api.waitForElevatedService();
      if (!mounted) return;
      setState(() {
        _isElevating = false;
        _elevationMsg = ready
            ? 'Full drive access enabled. You can now attach raw drives.'
            : 'Service is still restarting. Wait a moment and retry.';
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isElevating = false;
        _elevationMsg = 'Could not request administrator permission.';
      });
    }
  }

  @override
  void initState() {
    super.initState();
    Future.microtask(() => ref.read(proWorkspaceProvider.notifier).loadCases());
  }

  @override
  void dispose() {
    _titleCtrl.dispose();
    _examinerCtrl.dispose();
    _orgCtrl.dispose();
    _sourceCtrl.dispose();
    super.dispose();
  }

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
        title: 'Backend service unavailable',
        message: ws.error?.message ?? 'Start the local Aegis Recover service to manage forensic cases.',
        actionLabel: 'Retry connection',
        onAction: () => ref.read(proWorkspaceProvider.notifier).loadCases(),
        isDark: variant != AegisThemeVariant.light,
      );
    }

    return Padding(
      padding: const EdgeInsets.all(16),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Left: Cases list
          Expanded(
            flex: 3,
            child: Container(
              decoration: BoxDecoration(
                color: colors.panel,
                border: Border.all(color: colors.border),
                borderRadius: BorderRadius.circular(6),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Padding(
                    padding: const EdgeInsets.all(12),
                    child: Row(
                      children: [
                        Text(
                          'Forensic cases',
                          style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 14),
                        ),
                        const Spacer(),
                        OutlinedButton.icon(
                          onPressed: () => ref.read(proWorkspaceProvider.notifier).loadCases(),
                          icon: const Icon(LucideIcons.refreshCw, size: 14),
                          label: const Text('Refresh'),
                        ),
                      ],
                    ),
                  ),
                  Divider(height: 1, color: colors.border),
                  if (ws.isLoading && ws.cases.isEmpty)
                    const Expanded(child: Center(child: CircularProgressIndicator()))
                  else if (ws.cases.isEmpty)
                    Expanded(
                      child: AegisEmptyState(
                        icon: LucideIcons.folderOpen,
                        title: 'No forensic cases yet',
                        message: 'Create a new case on the right to attach read-only evidence media.',
                        isDark: variant != AegisThemeVariant.light,
                      ),
                    )
                  else
                    Expanded(
                      child: ListView.separated(
                        itemCount: ws.cases.length,
                        separatorBuilder: (_, __) => Divider(height: 1, color: colors.border),
                        itemBuilder: (context, idx) {
                          final c = ws.cases[idx];
                          final id = c['case_id'] as String? ?? '';
                          final isActive = id == ws.activeCaseId;
                          final sources = (c['sources'] as List<dynamic>? ?? []);
                          return ListTile(
                            selected: isActive,
                            selectedTileColor: colors.selectedRow,
                            dense: true,
                            title: Text(
                              '$id · ${c['title'] ?? ''}',
                              style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600),
                            ),
                            subtitle: Text(
                              'Examiner: ${c['examiner'] ?? ''} · ${sources.length} source(s)',
                              style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12),
                            ),
                            trailing: Wrap(
                              spacing: 8,
                              children: [
                                OutlinedButton(
                                  onPressed: () async {
                                    await ref.read(proWorkspaceProvider.notifier).openCase(id);
                                    ref.read(proTabProvider.notifier).state = ProTab.evidence;
                                  },
                                  child: Text(isActive ? 'Opened' : 'Open case'),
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
          ),
          const SizedBox(width: 16),
          // Right: Create Case & Attach Read-Only Source
          Expanded(
            flex: 2,
            child: SingleChildScrollView(
              child: Column(
                children: [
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
                          'New forensic case',
                          style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 14),
                        ),
                        const SizedBox(height: 12),
                        TextField(
                          controller: _titleCtrl,
                          enabled: !isAuditor,
                          decoration: const InputDecoration(labelText: 'Case title'),
                        ),
                        const SizedBox(height: 10),
                        TextField(
                          controller: _examinerCtrl,
                          enabled: !isAuditor,
                          decoration: const InputDecoration(labelText: 'Examiner'),
                        ),
                        const SizedBox(height: 10),
                        TextField(
                          controller: _orgCtrl,
                          enabled: !isAuditor,
                          decoration: const InputDecoration(labelText: 'Organisation (optional)'),
                        ),
                        const SizedBox(height: 14),
                        SizedBox(
                          width: double.infinity,
                          child: FilledButton(
                            onPressed: isAuditor
                                ? null
                                : () {
                                    if (_titleCtrl.text.trim().isEmpty ||
                                        _examinerCtrl.text.trim().isEmpty) {
                                      return;
                                    }
                                    ref.read(proWorkspaceProvider.notifier).createCase(
                                          title: _titleCtrl.text.trim(),
                                          examiner: _examinerCtrl.text.trim(),
                                          organisation: _orgCtrl.text.trim(),
                                        );
                                  },
                            child: Text(isAuditor
                                ? 'Read-only (Auditor role)'
                                : 'Create case'),
                          ),
                        ),
                      ],
                    ),
                  ),
                  if (ws.activeCase != null) ...[
                    const SizedBox(height: 16),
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
                            'Attach read-only evidence source',
                            style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 14),
                          ),
                          const SizedBox(height: 8),
                          Text(
                            'Source media is opened strictly read-only through ReadOnlyMedia.',
                            style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12),
                          ),
                          const SizedBox(height: 10),
                          Row(
                            children: [
                              Expanded(
                                child: TextField(
                                  controller: _sourceCtrl,
                                  enabled: !isAuditor,
                                  decoration: const InputDecoration(
                                    labelText: 'Image or device path',
                                    hintText: r'D:\Images\evidence.img',
                                  ),
                                ),
                              ),
                              const SizedBox(width: 8),
                              OutlinedButton.icon(
                                onPressed: isAuditor ? null : _pickImageFile,
                                icon: const Icon(LucideIcons.folderOpen, size: 14),
                                label: const Text('Browse'),
                              ),
                            ],
                          ),
                          if (ws.error != null || _elevationMsg != null) ...[
                            const SizedBox(height: 10),
                            Text(
                              _elevationMsg ?? ws.error!.message,
                              style: ForensicTheme.uiText(
                                colors,
                                color: _elevationMsg?.startsWith('Full drive') == true
                                    ? colors.success
                                    : colors.danger,
                                fontSize: 12,
                              ),
                            ),
                            if ((ws.error?.message.toLowerCase().contains('admin') ?? false) ||
                                (ws.error?.message.toLowerCase().contains('permission') ?? false) ||
                                (ws.error?.message.toLowerCase().contains('denied') ?? false)) ...[
                              const SizedBox(height: 6),
                              OutlinedButton.icon(
                                onPressed: _isElevating ? null : _requestElevation,
                                icon: const Icon(LucideIcons.shield, size: 14),
                                label: Text(_isElevating ? 'Enabling...' : 'Allow drive access'),
                              ),
                            ],
                          ],
                          const SizedBox(height: 12),
                          Row(
                            children: [
                              Expanded(
                                child: OutlinedButton(
                                  onPressed: isAuditor
                                      ? null
                                      : () {
                                          if (_sourceCtrl.text.trim().isEmpty) return;
                                          ref.read(proWorkspaceProvider.notifier).attachSource(
                                                ws.activeCaseId!,
                                                sourcePath: _sourceCtrl.text.trim(),
                                              );
                                        },
                                  child: const Text('Attach read-only'),
                                ),
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: FilledButton(
                                  onPressed: isAuditor || ws.primaryMediaId == null
                                      ? null
                                      : () {
                                          ref
                                              .read(proWorkspaceProvider.notifier)
                                              .startScan(ws.activeCaseId!);
                                          ref.read(proTabProvider.notifier).state =
                                              ProTab.liveScan;
                                        },
                                  child: const Text('Scan source'),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

