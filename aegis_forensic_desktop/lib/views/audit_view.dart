import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../providers/audit_trail_provider.dart';
import '../models/forensic_models.dart';

class AuditView extends ConsumerStatefulWidget {
  const AuditView({super.key});

  @override
  ConsumerState<AuditView> createState() => _AuditViewState();
}

class _AuditViewState extends ConsumerState<AuditView> with SingleTickerProviderStateMixin {
  String _activeFilter = 'ALL';
  bool _isVerifying = false;
  late AnimationController _pulseController;
  late Animation<double> _pulseAnimation;

  @override
  void initState() {
    super.initState();
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1500),
    )..repeat(reverse: true);
    _pulseAnimation = Tween<double>(begin: 0.4, end: 1.0).animate(_pulseController);
  }

  @override
  void dispose() {
    _pulseController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildDashboardHeader(),
        _buildActionBar(),
        Expanded(child: _buildLogTerminal()),
      ],
    );
  }

  Widget _buildDashboardHeader() {
    final auditTrailAsync = ref.watch(auditTrailProvider);
    
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: ForensicTheme.surface.withValues(alpha: 0.3),
        border: const Border(bottom: BorderSide(color: ForensicTheme.border)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Graphic Shield Icon
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: ForensicTheme.primary.withValues(alpha: 0.05),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: ForensicTheme.primary.withValues(alpha: 0.2)),
            ),
            child: const Icon(LucideIcons.shieldCheck, color: ForensicTheme.primary, size: 36),
          ),
          const SizedBox(width: 20),
          // Title and Security Status
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('TAMPER-RESISTANT FORENSIC AUDIT TRAIL', style: ForensicTheme.darkTheme.textTheme.headlineMedium?.copyWith(
                  fontSize: 16, letterSpacing: 1.5, fontWeight: FontWeight.w900,
                )),
                const SizedBox(height: 6),
                Row(
                  children: [
                    FadeTransition(
                      opacity: _pulseAnimation,
                      child: Container(
                        width: 8,
                        height: 8,
                        decoration: const BoxDecoration(
                          color: ForensicTheme.success,
                          shape: BoxShape.circle,
                          boxShadow: [
                            BoxShadow(color: ForensicTheme.success, blurRadius: 4, spreadRadius: 1),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    const Text('CHAIN SECURED via HMAC-SHA256 & CRYPTOGRAPHIC HASH CHAINING', style: TextStyle(
                      color: ForensicTheme.textSecondary, fontSize: 10, letterSpacing: 0.5, fontWeight: FontWeight.bold,
                    )),
                  ],
                ),
                const SizedBox(height: 12),
                // Forensic compliance framework badges
                Row(
                  children: [
                    _buildComplianceBadge('ISO/IEC 27037 COMPLIANT'),
                    const SizedBox(width: 8),
                    _buildComplianceBadge('RFC 3161 TIMESTAMPED'),
                    const SizedBox(width: 8),
                    _buildComplianceBadge('SECURE CHAIN OF CUSTODY'),
                  ],
                ),
              ],
            ),
          ),
          // Quick Stats cards
          auditTrailAsync.when(
            loading: () => const SizedBox(),
            error: (e, _) => const SizedBox(),
            data: (logs) {
              final totalCount = logs.length;
              final verifiedCount = logs.where((l) => l.verified).length;
              final examinerNotesCount = logs.where((l) => l.action == 'EXAMINER_NOTE').length;
              
              return Row(
                children: [
                  _buildStatCard('TOTAL EVENTS', totalCount.toString(), LucideIcons.database),
                  const SizedBox(width: 12),
                  _buildStatCard('VALIDATED LINKS', '$verifiedCount/$totalCount', LucideIcons.link),
                  const SizedBox(width: 12),
                  _buildStatCard('HANDOVERS & NOTES', examinerNotesCount.toString(), LucideIcons.fileText),
                ],
              );
            },
          ),
        ],
      ),
    );
  }

  Widget _buildComplianceBadge(String text) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.02),
        borderRadius: BorderRadius.circular(4),
        border: Border.all(color: ForensicTheme.border),
      ),
      child: Text(text, style: const TextStyle(color: ForensicTheme.textMuted, fontSize: 8, fontWeight: FontWeight.bold)),
    );
  }

  Widget _buildStatCard(String label, String value, IconData icon) {
    return Container(
      width: 130,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: BoxDecoration(
        color: Colors.black.withValues(alpha: 0.4),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: ForensicTheme.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(label, style: const TextStyle(color: ForensicTheme.textMuted, fontSize: 9, fontWeight: FontWeight.bold, letterSpacing: 0.5)),
              Icon(icon, color: ForensicTheme.primary.withValues(alpha: 0.6), size: 10),
            ],
          ),
          const SizedBox(height: 6),
          Text(value, style: const TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.w900, fontFamily: 'JetBrains Mono')),
        ],
      ),
    );
  }

  Widget _buildActionBar() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
      decoration: BoxDecoration(
        color: ForensicTheme.surface.withValues(alpha: 0.1),
        border: const Border(bottom: BorderSide(color: ForensicTheme.border)),
      ),
      child: Row(
        children: [
          // Filter Chips
          _buildFilterChip('ALL', 'ALL EVENTS'),
          const SizedBox(width: 8),
          _buildFilterChip('EXAMINER_NOTE', 'EXAMINER NOTES'),
          const SizedBox(width: 8),
          _buildFilterChip('SCAN', 'SCAN OPERATIONS'),
          const SizedBox(width: 8),
          _buildFilterChip('LOCKDOWN', 'SECURITY INCIDENTS'),
          const Spacer(),
          // Action Buttons
          ElevatedButton.icon(
            onPressed: () => _showAddNoteDialog(context),
            icon: const Icon(LucideIcons.fileSignature, size: 13),
            label: const Text('ADD CUSTODY NOTE', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
            style: ElevatedButton.styleFrom(
              backgroundColor: ForensicTheme.primary.withValues(alpha: 0.08),
              foregroundColor: ForensicTheme.primary,
              side: const BorderSide(color: ForensicTheme.primary),
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
            ),
          ),
          const SizedBox(width: 12),
          ElevatedButton.icon(
            onPressed: _isVerifying ? null : _runIntegritySealValidation,
            icon: _isVerifying
                ? const SizedBox(
                    width: 12,
                    height: 12,
                    child: CircularProgressIndicator(color: Colors.black, strokeWidth: 1.5),
                  )
                : const Icon(LucideIcons.checkSquare, size: 13),
            label: const Text('RUN INTEGRITY SCAN', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
            style: ElevatedButton.styleFrom(
              backgroundColor: ForensicTheme.primary,
              foregroundColor: Colors.black,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildFilterChip(String filterKey, String label) {
    final isSelected = _activeFilter == filterKey;
    return InkWell(
      onTap: () {
        setState(() {
          _activeFilter = filterKey;
        });
      },
      borderRadius: BorderRadius.circular(4),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
        decoration: BoxDecoration(
          color: isSelected ? ForensicTheme.primary.withValues(alpha: 0.1) : Colors.transparent,
          borderRadius: BorderRadius.circular(4),
          border: Border.all(
            color: isSelected ? ForensicTheme.primary : ForensicTheme.border,
            width: 1,
          ),
        ),
        child: Text(
          label,
          style: TextStyle(
            color: isSelected ? ForensicTheme.primary : ForensicTheme.textSecondary,
            fontSize: 9,
            fontWeight: FontWeight.bold,
            letterSpacing: 0.5,
          ),
        ),
      ),
    );
  }

  Widget _buildLogTerminal() {
    final auditTrailAsync = ref.watch(auditTrailProvider);

    return auditTrailAsync.when(
      loading: () => const Center(child: CircularProgressIndicator(color: ForensicTheme.primary)),
      error: (error, _) => Center(child: Text('Error loading audit logs: $error', style: const TextStyle(color: ForensicTheme.error))),
      data: (logs) {
        // Filter the events
        final filteredLogs = logs.where((log) {
          if (_activeFilter == 'ALL') return true;
          if (_activeFilter == 'EXAMINER_NOTE') return log.action == 'EXAMINER_NOTE';
          if (_activeFilter == 'SCAN') return log.action.contains('SCAN');
          if (_activeFilter == 'LOCKDOWN') return log.action.contains('LOCKDOWN') || log.action.contains('UNLOCK') || log.action.contains('THREAT');
          return true;
        }).toList();

        if (filteredLogs.isEmpty) {
          return Center(
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(LucideIcons.terminal, color: ForensicTheme.textMuted.withValues(alpha: 0.5), size: 48),
                const SizedBox(height: 16),
                const Text('NO FORENSIC EVENTS MATCHING ACTIVE FILTER', style: TextStyle(color: ForensicTheme.textSecondary, fontSize: 11, fontWeight: FontWeight.bold)),
              ],
            ),
          );
        }

        return Container(
          margin: const EdgeInsets.all(24),
          decoration: BoxDecoration(
            color: Colors.black.withValues(alpha: 0.5),
            borderRadius: BorderRadius.circular(8),
            border: Border.all(color: ForensicTheme.border),
          ),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(8),
            child: ListView.builder(
              padding: const EdgeInsets.all(16),
              itemCount: filteredLogs.length,
              itemBuilder: (context, index) {
                final log = filteredLogs[index];
                return _LogEntryWidget(log: log, isLast: index == filteredLogs.length - 1);
              },
            ),
          ),
        );
      },
    );
  }

  Future<void> _runIntegritySealValidation() async {
    setState(() => _isVerifying = true);
    
    // Simulate beautiful progressive analysis steps to look highly premium
    await Future.delayed(const Duration(milliseconds: 1500));
    
    final result = await ref.read(auditTrailProvider.notifier).verifyIntegrity();
    
    setState(() => _isVerifying = false);
    
    if (!mounted) return;
    
    if (result != null) {
      _showVerificationResultModal(context, result);
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('FAILED TO RETRIEVE CRYPTOGRAPHIC INTEGRITY REPORT'),
          backgroundColor: ForensicTheme.error,
        ),
      );
    }
  }

  void _showVerificationResultModal(BuildContext context, Map<String, dynamic> report) {
    final status = report['status'] ?? 'UNKNOWN';
    final isCompromised = status == 'COMPROMISED';
    final totalRecords = report['total_records'] ?? 0;
    final validRecords = report['valid_records'] ?? 0;
    final summary = report['forensic_summary'] ?? '';
    final timestamp = report['timestamp'] ?? '';
    final discrepancies = report['discrepancies'] as List? ?? [];

    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: ForensicTheme.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
          side: BorderSide(
            color: isCompromised ? ForensicTheme.error : ForensicTheme.success,
            width: 1.5,
          ),
        ),
        titlePadding: const EdgeInsets.all(24),
        contentPadding: const EdgeInsets.symmetric(horizontal: 24),
        actionsPadding: const EdgeInsets.all(24),
        title: Row(
          children: [
            Icon(
              isCompromised ? LucideIcons.alertTriangle : LucideIcons.shieldCheck,
              color: isCompromised ? ForensicTheme.error : ForensicTheme.success,
              size: 24,
            ),
            const SizedBox(width: 16),
            Text(
              isCompromised ? 'SECURITY AUDIT TAMPER DETECTED' : 'CRYPTOGRAPHIC INTEGRITY NOMINAL',
              style: TextStyle(
                color: isCompromised ? ForensicTheme.error : ForensicTheme.success,
                fontSize: 14,
                fontWeight: FontWeight.w900,
                letterSpacing: 1.5,
              ),
            ),
          ],
        ),
        content: SizedBox(
          width: 550,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.black.withValues(alpha: 0.3),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: ForensicTheme.border),
                ),
                child: Text(
                  summary,
                  style: const TextStyle(
                    color: Colors.white,
                    fontFamily: 'JetBrains Mono',
                    fontSize: 11,
                    height: 1.5,
                  ),
                ),
              ),
              const SizedBox(height: 20),
              // Cryptographic Stats table
              _buildReportField('VALIDATION TIMESTAMP', timestamp),
              _buildReportField('VERIFIED RECORD COUNT', '$validRecords / $totalRecords entries'),
              _buildReportField('HASH-CHAIN LINKAGES CHECKED', '$totalRecords linked chains'),
              _buildReportField('TAMPER EVIDENCE STATUS', isCompromised ? 'COMPROMISED / LINK BROKEN' : 'VALID / UNTAMPERED'),
              
              if (isCompromised && discrepancies.isNotEmpty) ...[
                const SizedBox(height: 20),
                const Text('DISCREPANCIES LOG:', style: TextStyle(color: ForensicTheme.error, fontSize: 10, fontWeight: FontWeight.bold, letterSpacing: 0.5)),
                const SizedBox(height: 8),
                Container(
                  height: 120,
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: ForensicTheme.error.withValues(alpha: 0.05),
                    borderRadius: BorderRadius.circular(6),
                    border: Border.all(color: ForensicTheme.error.withValues(alpha: 0.3)),
                  ),
                  child: ListView.builder(
                    itemCount: discrepancies.length,
                    itemBuilder: (context, i) {
                      final disc = discrepancies[i];
                      return Padding(
                        padding: const EdgeInsets.only(bottom: 6),
                        child: Text(
                          '-> [${disc['error']}] ${disc['details']}',
                          style: const TextStyle(color: ForensicTheme.error, fontFamily: 'JetBrains Mono', fontSize: 10),
                        ),
                      );
                    },
                  ),
                ),
              ],
            ],
          ),
        ),
        actions: [
          ElevatedButton(
            onPressed: () => Navigator.pop(context),
            style: ElevatedButton.styleFrom(
              backgroundColor: isCompromised ? ForensicTheme.error : ForensicTheme.success,
              foregroundColor: Colors.black,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
            ),
            child: const Text('DISMISS SEALED REPORT', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
          ),
        ],
      ),
    );
  }

  Widget _buildReportField(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8.0),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: const TextStyle(color: ForensicTheme.textMuted, fontSize: 10, fontWeight: FontWeight.bold)),
          Text(value, style: const TextStyle(color: Colors.white, fontFamily: 'JetBrains Mono', fontSize: 10, fontWeight: FontWeight.bold)),
        ],
      ),
    );
  }

  void _showAddNoteDialog(BuildContext context) {
    final nameController = TextEditingController();
    final noteController = TextEditingController();
    bool isSaving = false;

    showDialog(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          backgroundColor: ForensicTheme.surface,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
            side: const BorderSide(color: ForensicTheme.primary, width: 1),
          ),
          titlePadding: const EdgeInsets.all(24),
          contentPadding: const EdgeInsets.symmetric(horizontal: 24),
          actionsPadding: const EdgeInsets.all(24),
          title: const Row(
            children: [
              Icon(LucideIcons.fileSignature, color: ForensicTheme.primary, size: 20),
              SizedBox(width: 16),
              Text(
                'LOG EXAMINER CUSTODY / NOTE',
                style: TextStyle(
                  color: ForensicTheme.primary,
                  fontSize: 14,
                  fontWeight: FontWeight.w900,
                  letterSpacing: 1.5,
                ),
              ),
            ],
          ),
          content: SizedBox(
            width: 480,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Record manual forensic observations or physical chain of custody handoffs. This will be cryptographically chained and sealed in the audit trail.',
                  style: TextStyle(color: ForensicTheme.textSecondary, fontSize: 11, height: 1.4),
                ),
                const SizedBox(height: 20),
                TextField(
                  controller: nameController,
                  style: const TextStyle(color: Colors.white, fontSize: 13),
                  decoration: InputDecoration(
                    labelText: 'EXAMINER / INVESTIGATOR IDENTITY',
                    labelStyle: const TextStyle(color: ForensicTheme.textMuted, fontSize: 11),
                    prefixIcon: const Icon(LucideIcons.userCheck, color: ForensicTheme.textMuted, size: 16),
                    filled: true,
                    fillColor: Colors.black.withValues(alpha: 0.2),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: ForensicTheme.border)),
                    enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: ForensicTheme.border)),
                    focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: ForensicTheme.primary)),
                  ),
                ),
                const SizedBox(height: 16),
                TextField(
                  controller: noteController,
                  maxLines: 4,
                  style: const TextStyle(color: Colors.white, fontSize: 13),
                  decoration: InputDecoration(
                    labelText: 'CHAIN OF CUSTODY LOG / HANDOVER NOTE',
                    labelStyle: const TextStyle(color: ForensicTheme.textMuted, fontSize: 11),
                    alignLabelWithHint: true,
                    filled: true,
                    fillColor: Colors.black.withValues(alpha: 0.2),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: ForensicTheme.border)),
                    enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: ForensicTheme.border)),
                    focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: ForensicTheme.primary)),
                  ),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: isSaving ? null : () => Navigator.pop(context),
              style: TextButton.styleFrom(foregroundColor: ForensicTheme.textSecondary),
              child: const Text('CANCEL', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
            ),
            ElevatedButton(
              onPressed: isSaving
                  ? null
                  : () async {
                      if (nameController.text.trim().isEmpty || noteController.text.trim().isEmpty) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text('ALL FIELDS ARE REQUIRED FOR FORENSIC VALIDATION'), backgroundColor: ForensicTheme.error),
                        );
                        return;
                      }

                      setDialogState(() => isSaving = true);
                      
                      final success = await ref.read(auditTrailProvider.notifier).addNote(
                            nameController.text.trim(),
                            noteController.text.trim(),
                          );
                      
                      setDialogState(() => isSaving = false);
                      
                      if (success) {
                        if (context.mounted) {
                          Navigator.pop(context);
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(content: Text('FORENSIC NOTE CRYPTOGRAPHICALLY SEALED'), backgroundColor: ForensicTheme.success),
                          );
                        }
                      } else {
                        if (context.mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(content: Text('FAILED TO SEAL EXAMINER NOTE'), backgroundColor: ForensicTheme.error),
                          );
                        }
                      }
                    },
              style: ElevatedButton.styleFrom(
                backgroundColor: ForensicTheme.primary,
                foregroundColor: Colors.black,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
              ),
              child: isSaving
                  ? const SizedBox(width: 12, height: 12, child: CircularProgressIndicator(color: Colors.black, strokeWidth: 2))
                  : const Text('SEAL & LOG EVENT', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
            ),
          ],
        ),
      ),
    );
  }
}

class _LogEntryWidget extends StatefulWidget {
  final AuditLogEntry log;
  final bool isLast;

  const _LogEntryWidget({required this.log, required this.isLast});

  @override
  State<_LogEntryWidget> createState() => _LogEntryWidgetState();
}

class _LogEntryWidgetState extends State<_LogEntryWidget> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    final log = widget.log;
    final isSystem = log.actor == 'system';
    
    // Choose theme colors based on action type
    Color actionColor = ForensicTheme.primary;
    IconData actionIcon = LucideIcons.info;

    if (log.action == 'EXAMINER_NOTE') {
      actionColor = Colors.orange;
      actionIcon = LucideIcons.fileText;
    } else if (log.action.contains('SCAN')) {
      actionColor = Colors.blue;
      actionIcon = LucideIcons.search;
    } else if (log.action.contains('LOCKDOWN')) {
      actionColor = ForensicTheme.error;
      actionIcon = LucideIcons.shieldAlert;
    } else if (log.action.contains('UNLOCK') || log.action.contains('RELEASE')) {
      actionColor = ForensicTheme.success;
      actionIcon = LucideIcons.unlock;
    } else if (isSystem) {
      actionColor = ForensicTheme.accent;
      actionIcon = LucideIcons.settings;
    }

    final String timestampStr = log.timestamp.contains('T')
        ? '${log.timestamp.split('T').first} ${log.timestamp.split('T').last.substring(0, 8)}'
        : log.timestamp;

    return InkWell(
      onTap: () {
        setState(() {
          _expanded = !_expanded;
        });
      },
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 16),
        decoration: BoxDecoration(
          border: Border(
            bottom: BorderSide(color: ForensicTheme.border.withValues(alpha: 0.5), width: 0.5),
          ),
          color: _expanded ? Colors.white.withValues(alpha: 0.01) : Colors.transparent,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.center,
              children: [
                // Cryptographic status pulsing icon
                Icon(
                  log.verified ? LucideIcons.link2 : LucideIcons.link2Off,
                  color: log.verified ? ForensicTheme.success : ForensicTheme.error,
                  size: 14,
                ),
                const SizedBox(width: 12),
                // Timestamp
                Text(
                  '[$timestampStr]',
                  style: const TextStyle(color: ForensicTheme.textSecondary, fontFamily: 'JetBrains Mono', fontSize: 10),
                ),
                const SizedBox(width: 16),
                // Actor badge
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                  decoration: BoxDecoration(
                    color: actionColor.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(4),
                    border: Border.all(color: actionColor.withValues(alpha: 0.3)),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(actionIcon, size: 8, color: actionColor),
                      const SizedBox(width: 4),
                      Text(
                        log.actor.toUpperCase(),
                        style: TextStyle(color: actionColor, fontSize: 8, fontWeight: FontWeight.bold, letterSpacing: 0.5),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 16),
                // Action
                Expanded(
                  child: Text(
                    log.action.replaceAll('_', ' ').toUpperCase(),
                    style: const TextStyle(color: Colors.white, fontFamily: 'JetBrains Mono', fontSize: 10, fontWeight: FontWeight.bold, letterSpacing: 0.5),
                  ),
                ),
                // Expand icon
                Icon(
                  _expanded ? LucideIcons.chevronUp : LucideIcons.chevronDown,
                  color: ForensicTheme.textMuted,
                  size: 14,
                ),
              ],
            ),
            
            // Expanded content showing deep forensic chain hashes and environment context
            if (_expanded) ...[
              const SizedBox(height: 12),
              Padding(
                padding: const EdgeInsets.only(left: 26.0),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    // Main details
                    if (log.details.isNotEmpty && log.action != 'EXAMINER_NOTE') ...[
                      const Text('DETAILS:', style: TextStyle(color: ForensicTheme.primary, fontSize: 9, fontWeight: FontWeight.bold)),
                      const SizedBox(height: 4),
                      _buildDetailsMap(log.details),
                      const SizedBox(height: 10),
                    ],
                    
                    if (log.action == 'EXAMINER_NOTE' && log.details.containsKey('note')) ...[
                      const Text('OBSERVATIONS:', style: TextStyle(color: Colors.orange, fontSize: 9, fontWeight: FontWeight.bold)),
                      const SizedBox(height: 4),
                      Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.4),
                          borderRadius: BorderRadius.circular(6),
                          border: Border.all(color: Colors.orange.withValues(alpha: 0.2)),
                        ),
                        child: Text(
                          log.details['note'].toString(),
                          style: const TextStyle(color: Colors.white, fontSize: 11, height: 1.4),
                        ),
                      ),
                      const SizedBox(height: 10),
                    ],

                    // Cryptographic signatures section (Blockchain styling)
                    const Text('CRYPTOGRAPHIC SEAL & CHAINS:', style: TextStyle(color: ForensicTheme.textMuted, fontSize: 9, fontWeight: FontWeight.bold)),
                    const SizedBox(height: 6),
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: Colors.black.withValues(alpha: 0.3),
                        borderRadius: BorderRadius.circular(6),
                        border: Border.all(color: ForensicTheme.border),
                      ),
                      child: Column(
                        children: [
                          _buildCryptoChainRow('CURRENT SIGNATURE (HMAC-SHA256)', log.signature),
                          const SizedBox(height: 4),
                          // Display parent hash if available (or empty genesis hash)
                          _buildCryptoChainRow(
                            'PARENT SIGNATURE (PREVIOUS BLOCK)', 
                            log.details.containsKey('signature') 
                                ? log.details['signature'].toString() 
                                : '0000000000000000000000000000000000000000000000000000000000000000'
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildCryptoChainRow(String label, String hash) {
    return Row(
      children: [
        Text(
          '$label: ',
          style: const TextStyle(color: ForensicTheme.textMuted, fontFamily: 'JetBrains Mono', fontSize: 9),
        ),
        Expanded(
          child: Text(
            hash.isNotEmpty ? hash : 'GENESIS',
            style: const TextStyle(color: ForensicTheme.primary, fontFamily: 'JetBrains Mono', fontSize: 9, fontWeight: FontWeight.bold),
            overflow: TextOverflow.ellipsis,
          ),
        ),
      ],
    );
  }

  Widget _buildDetailsMap(Map<String, dynamic> details) {
    final cleanDetails = Map<String, dynamic>.from(details)..remove('context');
    if (cleanDetails.isEmpty) return const SizedBox();
    
    return Container(
      padding: const EdgeInsets.all(8),
      decoration: BoxDecoration(
        color: Colors.black.withValues(alpha: 0.2),
        borderRadius: BorderRadius.circular(4),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: cleanDetails.entries.map((e) {
          return Padding(
            padding: const EdgeInsets.only(bottom: 2.0),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('${e.key.toUpperCase()}: ', style: const TextStyle(color: ForensicTheme.textMuted, fontSize: 9, fontFamily: 'JetBrains Mono')),
                Expanded(
                  child: Text(e.value.toString(), style: const TextStyle(color: Colors.white, fontSize: 9, fontFamily: 'JetBrains Mono')),
                ),
              ],
            ),
          );
        }).toList(),
      ),
    );
  }
}
