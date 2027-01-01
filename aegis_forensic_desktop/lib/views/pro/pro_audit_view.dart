import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../providers/pro_workspace_provider.dart';

/// Audit & Verification (Mockup 3): Virtual-scrolled chain table + Independent verification panel.
class ProAuditView extends ConsumerStatefulWidget {
  const ProAuditView({super.key});

  @override
  ConsumerState<ProAuditView> createState() => _ProAuditViewState();
}

class _ProAuditViewState extends ConsumerState<ProAuditView> {
  final _actionFilterCtrl = TextEditingController();

  @override
  void dispose() {
    _actionFilterCtrl.dispose();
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
        title: 'Disconnected from audit service',
        message: ws.error?.message ?? 'Reconnect to inspect or verify the audit chain.',
        isDark: variant != AegisThemeVariant.light,
      );
    }

    if (ws.activeCase == null) {
      return AegisEmptyState(
        icon: LucideIcons.shieldCheck,
        title: 'No case opened',
        message: 'Open a forensic case to inspect its cryptographic chain of custody.',
        actionLabel: 'Open Cases',
        onAction: () => ref.read(proTabProvider.notifier).state = ProTab.cases,
        isDark: variant != AegisThemeVariant.light,
      );
    }

    final ver = ws.verificationResult;
    final verStatus = ver?['status'] as String?;
    final isTampered = verStatus == 'TAMPERED';
    final isVerified = verStatus == 'VERIFIED';
    final checks = (ver?['checks'] as Map<String, dynamic>? ?? {});

    return Padding(
      padding: const EdgeInsets.all(14),
      child: Column(
        children: [
          if (isTampered)
            Container(
              width: double.infinity,
              margin: const EdgeInsets.only(bottom: 12),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: colors.danger.withValues(alpha: 0.14),
                border: Border.all(color: colors.danger),
                borderRadius: BorderRadius.circular(6),
              ),
              child: Row(
                children: [
                  Icon(LucideIcons.alertTriangle, color: colors.danger, size: 18),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      'Tamper detected: cryptographic verification failed. '
                      '${(ver?['discrepancies'] as List<dynamic>? ?? []).join('; ')}',
                      style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, color: colors.danger),
                    ),
                  ),
                ],
              ),
            ),
          Expanded(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                // Left: Chain of custody table
                Expanded(
                  flex: 3,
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
                              Text('Chain of custody',
                                  style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 14)),
                              const SizedBox(width: 10),
                              if (verStatus != null)
                                StatusBadge(
                                  label: isVerified ? 'Verified' : verStatus,
                                  color: isVerified ? colors.success : colors.danger,
                                  
                                ),
                              const Spacer(),
                              SizedBox(
                                width: 180,
                                height: 30,
                                child: TextField(
                                  controller: _actionFilterCtrl,
                                  style: ForensicTheme.uiText(colors, fontSize: 12),
                                  decoration: const InputDecoration(
                                    hintText: 'Filter action',
                                    contentPadding: EdgeInsets.symmetric(horizontal: 8, vertical: 0),
                                  ),
                                  onSubmitted: (_) => ref
                                      .read(proWorkspaceProvider.notifier)
                                      .loadAudit(ws.activeCaseId!, action: _actionFilterCtrl.text.trim()),
                                ),
                              ),
                              const SizedBox(width: 8),
                              OutlinedButton(
                                onPressed: () => ref
                                    .read(proWorkspaceProvider.notifier)
                                    .loadAudit(ws.activeCaseId!),
                                child: const Text('Refresh'),
                              ),
                            ],
                          ),
                        ),
                        Divider(height: 1, color: colors.border),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
                          child: Row(
                            children: [
                              SizedBox(width: 48, child: Text('Seq', style: _hdrStyle(colors))),
                              SizedBox(width: 110, child: Text('Time (UTC)', style: _hdrStyle(colors))),
                              Expanded(flex: 2, child: Text('Operator', style: _hdrStyle(colors))),
                              Expanded(flex: 2, child: Text('Action', style: _hdrStyle(colors))),
                              Expanded(flex: 3, child: Text('Details', style: _hdrStyle(colors))),
                              SizedBox(width: 120, child: Text('Entry hash', style: _hdrStyle(colors))),
                            ],
                          ),
                        ),
                        Divider(height: 1, color: colors.border),
                        Expanded(
                          child: ws.auditEntries.isEmpty
                              ? AegisEmptyState(
                                  icon: LucideIcons.list,
                                  title: 'No audit entries',
                                  message: 'Actions performed in this case appear here.',
                                  isDark: variant != AegisThemeVariant.light,
                                )
                              : ListView.builder(
                                  itemCount: ws.auditEntries.length,
                                  itemBuilder: (context, idx) {
                                    final e = ws.auditEntries[idx];
                                    final isCp = e['is_checkpoint'] == true;
                                    final ts = (e['timestamp'] as String? ?? '');
                                    final shortTs = ts.contains('T') ? ts.split('T').last.split('.').first : ts;
                                    final hash = e['entry_hash'] as String? ?? '';
                                    return Container(
                                      color: isCp
                                          ? colors.success.withValues(alpha: 0.12)
                                          : Colors.transparent,
                                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
                                      child: Row(
                                        children: [
                                          SizedBox(
                                            width: 48,
                                            child: Text('${e['seq'] ?? ''}',
                                                style: ForensicTheme.monoText(colors, fontSize: 12)),
                                          ),
                                          SizedBox(
                                            width: 110,
                                            child: Text(shortTs,
                                                style: ForensicTheme.monoText(
                                                    colors, fontSize: 11.5, color: colors.textMuted)),
                                          ),
                                          Expanded(
                                            flex: 2,
                                            child: Text('${e['operator'] ?? ''}',
                                                overflow: TextOverflow.ellipsis,
                                                style: ForensicTheme.uiText(colors, color: colors.textMuted)),
                                          ),
                                          Expanded(
                                            flex: 2,
                                            child: Text('${e['action'] ?? ''}',
                                                overflow: TextOverflow.ellipsis,
                                                style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w500)),
                                          ),
                                          Expanded(
                                            flex: 3,
                                            child: Text('${e['details'] ?? ''}',
                                                overflow: TextOverflow.ellipsis,
                                                style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12)),
                                          ),
                                          SizedBox(
                                            width: 120,
                                            child: Text(
                                              isCp ? 'signed' : (hash.length > 10 ? '${hash.substring(0, 10)}…' : hash),
                                              style: ForensicTheme.monoText(
                                                colors,
                                                fontSize: 11.5,
                                                color: isCp ? colors.success : colors.textMuted,
                                              ),
                                            ),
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
                const SizedBox(width: 14),
                // Right: Independent verification panel
                SizedBox(
                  width: 340,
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
                        Text('Independent verification',
                            style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 14)),
                        const SizedBox(height: 8),
                        Text(
                          'Checked with the case public key. No secret key is needed to verify.',
                          style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12),
                        ),
                        const SizedBox(height: 16),
                        _checkRow(
                          'Hash chain intact',
                          checks['hash_chain'] as Map<String, dynamic>?,
                          colors,
                        ),
                        _checkRow(
                          'Checkpoint signatures valid',
                          checks['checkpoint_signatures'] as Map<String, dynamic>?,
                          colors,
                        ),
                        _checkRow(
                          'Manifest signature valid',
                          checks['manifest_signature'] as Map<String, dynamic>?,
                          colors,
                        ),
                        _checkRow(
                          'Artifact hashes match files',
                          checks['artifact_hashes'] as Map<String, dynamic>?,
                          colors,
                        ),
                        const SizedBox(height: 16),
                        if (ver?['verify_command'] != null) ...[
                          Text('Verify on any other computer',
                              style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 11.5)),
                          const SizedBox(height: 6),
                          Container(
                            width: double.infinity,
                            padding: const EdgeInsets.all(10),
                            decoration: BoxDecoration(
                              color: colors.background,
                              border: Border.all(color: colors.border),
                              borderRadius: BorderRadius.circular(4),
                            ),
                            child: SelectableText(
                              ver!['verify_command'] as String,
                              style: ForensicTheme.monoText(colors, fontSize: 11.5),
                            ),
                          ),
                        ],
                        const Spacer(),
                        Row(
                          children: [
                            OutlinedButton(
                              onPressed: () => ref
                                  .read(proWorkspaceProvider.notifier)
                                  .verifyAudit(ws.activeCaseId!),
                              child: const Text('Verify again'),
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: FilledButton(
                                onPressed: isAuditor
                                    ? null
                                    : () => ref
                                        .read(proWorkspaceProvider.notifier)
                                        .exportVerifierBundle(ws.activeCaseId!),
                                child: Text(isAuditor
                                    ? 'Read-only'
                                    : 'Export verifier bundle'),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _checkRow(String title, Map<String, dynamic>? check, AegisColorTokens colors) {
    final passed = check?['passed'] as bool?;
    final icon = passed == null
        ? LucideIcons.circle
        : (passed ? LucideIcons.check : LucideIcons.xCircle);
    final color = passed == null
        ? colors.textMuted
        : (passed ? colors.success : colors.danger);

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        children: [
          Icon(icon, size: 16, color: color),
          const SizedBox(width: 10),
          Expanded(
            child: Text(title, style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w500)),
          ),
        ],
      ),
    );
  }

  TextStyle _hdrStyle(AegisColorTokens colors) =>
      ForensicTheme.uiText(colors, fontSize: 11.5, fontWeight: FontWeight.w600, color: colors.textMuted);
}

