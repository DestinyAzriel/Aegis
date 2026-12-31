import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../providers/pro_workspace_provider.dart';

/// Report Builder (Mockup 4): Template + Fields + Sections + Live Preview + Generate.
class ProReportsView extends ConsumerStatefulWidget {
  const ProReportsView({super.key});

  @override
  ConsumerState<ProReportsView> createState() => _ProReportsViewState();
}

class _ProReportsViewState extends ConsumerState<ProReportsView> {
  String _templateId = 'forensic_case_report';
  String _format = 'html';
  final _examinerCtrl = TextEditingController();
  final _orgCtrl = TextEditingController();
  final _destCtrl = TextEditingController();
  final Set<String> _selectedSections = {
    'case_summary',
    'evidence_source',
    'method_versions',
    'artifact_inventory',
    'recoverability_summary',
    'repairs_performed',
    'audit_extract',
  };

  @override
  void dispose() {
    _examinerCtrl.dispose();
    _orgCtrl.dispose();
    _destCtrl.dispose();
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
        title: 'Disconnected',
        message: ws.error?.message ?? 'Reconnect to build or export reports.',
        isDark: variant != AegisThemeVariant.light,
      );
    }

    if (ws.activeCase == null) {
      return AegisEmptyState(
        icon: LucideIcons.fileText,
        title: 'No case opened',
        message: 'Open a forensic case to configure and generate reports.',
        actionLabel: 'Open Cases',
        onAction: () => ref.read(proTabProvider.notifier).state = ProTab.cases,
        isDark: variant != AegisThemeVariant.light,
      );
    }

    final c = ws.activeCase!;
    final examiner = _examinerCtrl.text.isNotEmpty
        ? _examinerCtrl.text
        : (c['examiner'] as String? ?? '');
    final sources = (c['sources'] as List<dynamic>? ?? []);
    final byType = ws.facets['file_type'] ?? {};

    return Padding(
      padding: const EdgeInsets.all(14),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Left: Report Builder Configuration
          SizedBox(
            width: 300,
            child: Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: colors.panel,
                border: Border.all(color: colors.border),
                borderRadius: BorderRadius.circular(6),
              ),
              child: ListView(
                children: [
                  Text('Report builder',
                      style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 14)),
                  const SizedBox(height: 12),
                  DropdownButtonFormField<String>(
                    initialValue: _templateId,
                    isExpanded: true,
                    decoration: const InputDecoration(labelText: 'Template'),
                    items: const [
                      DropdownMenuItem(value: 'forensic_case_report', child: Text('Forensic case report')),
                      DropdownMenuItem(value: 'executive_summary', child: Text('Executive summary')),
                      DropdownMenuItem(value: 'chain_of_custody', child: Text('Chain of custody extract')),
                    ],
                    onChanged: (v) => setState(() => _templateId = v ?? _templateId),
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _examinerCtrl,
                    decoration: InputDecoration(
                      labelText: 'Examiner',
                      hintText: c['examiner'] as String? ?? '',
                    ),
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _orgCtrl,
                    decoration: InputDecoration(
                      labelText: 'Organisation',
                      hintText: c['organisation'] as String? ?? '',
                    ),
                  ),
                  const SizedBox(height: 14),
                  Text('Sections',
                      style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12)),
                  const SizedBox(height: 6),
                  for (final sec in ws.reportSections)
                    CheckboxListTile(
                      dense: true,
                      contentPadding: EdgeInsets.zero,
                      controlAffinity: ListTileControlAffinity.leading,
                      value: _selectedSections.contains(sec['id']),
                      title: Text(
                        sec['label'] as String? ?? '',
                        style: ForensicTheme.uiText(colors, fontSize: 12.5),
                      ),
                      onChanged: (checked) {
                        setState(() {
                          final id = sec['id'] as String;
                          if (checked == true) {
                            _selectedSections.add(id);
                          } else {
                            _selectedSections.remove(id);
                          }
                        });
                      },
                    ),
                ],
              ),
            ),
          ),
          const SizedBox(width: 14),
          // Center: Live Document Preview
          Expanded(
            child: Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                color: colors.background,
                border: Border.all(color: colors.border),
                borderRadius: BorderRadius.circular(6),
              ),
              child: Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 680),
                  child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(28),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(4),
                    ),
                    child: SingleChildScrollView(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            _templateId == 'executive_summary'
                                ? 'Executive summary'
                                : (_templateId == 'chain_of_custody'
                                    ? 'Chain of custody extract'
                                    : 'Forensic case report'),
                            style: const TextStyle(
                              color: Color(0xFF16293F),
                              fontSize: 20,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            'Case ${c['case_id']} · Examiner $examiner',
                            style: const TextStyle(color: Color(0xFF526277), fontSize: 12.5),
                          ),
                          const Divider(height: 28, color: Color(0xFFE2E8F0)),
                          _paperRow('Source', sources.isNotEmpty ? '${(sources.first as Map)['label']}' : 'None attached'),
                          _paperRow('Artifacts found', '${ws.totalArtifacts}'),
                          _paperRow(
                            'Audit chain',
                            ws.verificationResult?['status'] == 'VERIFIED'
                                ? 'Verified · ${ws.auditEntries.length} entries'
                                : '${ws.auditEntries.length} entries',
                          ),
                          if (byType.isNotEmpty) ...[
                            const SizedBox(height: 18),
                            const Text(
                              'Artifacts by type',
                              style: TextStyle(
                                color: Color(0xFF16293F),
                                fontSize: 13.5,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                            const SizedBox(height: 10),
                            for (final entry in byType.entries.take(6))
                              Padding(
                                padding: const EdgeInsets.symmetric(vertical: 3),
                                child: Row(
                                  children: [
                                    SizedBox(
                                      width: 80,
                                      child: Text(
                                        entry.key,
                                        style: const TextStyle(color: Color(0xFF16293F), fontSize: 12),
                                      ),
                                    ),
                                    Expanded(
                                      child: LinearProgressIndicator(
                                        value: ws.totalArtifacts > 0
                                            ? (entry.value / ws.totalArtifacts).clamp(0.05, 1.0)
                                            : 0.1,
                                        backgroundColor: const Color(0xFFE2E8F0),
                                        color: const Color(0xFF2B6DE0),
                                        minHeight: 8,
                                      ),
                                    ),
                                    const SizedBox(width: 10),
                                    Text(
                                      '${entry.value}',
                                      style: const TextStyle(color: Color(0xFF526277), fontSize: 12),
                                    ),
                                  ],
                                ),
                              ),
                          ],
                          const SizedBox(height: 24),
                          const Text(
                            'Recoverability labels describe the state of the data on the source. They are not a guarantee of recovery.',
                            style: TextStyle(color: Color(0xFF526277), fontSize: 11.5),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(width: 14),
          // Right: Output & Generate
          SizedBox(
            width: 280,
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
                  Text('Output',
                      style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 14)),
                  const SizedBox(height: 12),
                  DropdownButtonFormField<String>(
                    initialValue: _format,
                    isExpanded: true,
                    decoration: const InputDecoration(labelText: 'Format'),
                    items: const [
                      DropdownMenuItem(value: 'html', child: Text('HTML')),
                      DropdownMenuItem(value: 'csv', child: Text('CSV')),
                      DropdownMenuItem(value: 'pdf', child: Text('PDF · A4')),
                    ],
                    onChanged: (v) => setState(() => _format = v ?? 'html'),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _destCtrl,
                    decoration: const InputDecoration(
                      labelText: 'Save to (optional)',
                      hintText: 'Case reports folder',
                    ),
                  ),
                  const SizedBox(height: 12),
                  Text(
                    'The report includes a signed manifest and the verification steps, so anyone can check it independently.',
                    style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12),
                  ),
                  const Spacer(),
                  if (ws.statusMessage != null) ...[
                    Text(
                      ws.statusMessage!,
                      style: ForensicTheme.uiText(colors, color: colors.success, fontSize: 12),
                    ),
                    const SizedBox(height: 8),
                  ],
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton(
                      onPressed: isAuditor
                          ? null
                          : () => ref.read(proWorkspaceProvider.notifier).generateReport(
                                ws.activeCaseId!,
                                templateId: _templateId,
                                sections: _selectedSections.toList(),
                                format: _format,
                                examiner: _examinerCtrl.text.trim(),
                                organisation: _orgCtrl.text.trim(),
                                destinationDir: _destCtrl.text.trim(),
                              ),
                      child: Text(isAuditor
                          ? 'Read-only (Auditor role)'
                          : 'Generate report'),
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

  Widget _paperRow(String label, String val) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        children: [
          SizedBox(
            width: 130,
            child: Text(label, style: const TextStyle(color: Color(0xFF526277), fontSize: 12.5)),
          ),
          Expanded(
            child: Text(val, style: const TextStyle(color: Color(0xFF16293F), fontSize: 12.5)),
          ),
        ],
      ),
    );
  }
}

