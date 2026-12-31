import 'dart:math' as math;
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../providers/forensic_providers.dart';

class ActiveScansTable extends ConsumerWidget {
  const ActiveScansTable({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final realJobs = ref.watch(activeJobsProvider);

    // Combine real jobs with mock jobs
    final List<Map<String, dynamic>> displayedJobs = [];

    // Add any real active workloads from Riverpod provider first
    for (final job in realJobs) {
      final safeSessionId = job.sessionId;
      displayedJobs.add({
        'jobId': job.jobId,
        'targetDevice': safeSessionId.substring(0, math.min(safeSessionId.length, 25)),
        'protocol': job.phaseLabel ?? 'Forensic Carve',
        'progress': job.progress / 100.0,
        'status': job.state.toUpperCase(),
      });
    }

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
              const Icon(LucideIcons.search, color: ForensicTheme.primary, size: 18),
              const SizedBox(width: 12),
              const Text(
                'ACTIVE SCANS & FORENSIC JOBS',
                style: TextStyle(
                  color: ForensicTheme.textPrimary,
                  fontSize: 12,
                  fontWeight: FontWeight.bold,
                  letterSpacing: 1.5,
                ),
              ),
            ],
          ),
          const SizedBox(height: 24),
          
          // Table layout matching the mockup perfectly
          Table(
            columnWidths: const {
              0: FlexColumnWidth(1.2), // Job ID
              1: FlexColumnWidth(2.5), // Target Device
              2: FlexColumnWidth(1.8), // Protocol
              3: FlexColumnWidth(2.2), // Progress
              4: FlexColumnWidth(1.5), // Status
              5: FlexColumnWidth(0.6), // Actions
            },
            defaultVerticalAlignment: TableCellVerticalAlignment.middle,
            children: [
              // Header Row
              TableRow(
                decoration: const BoxDecoration(
                  border: Border(bottom: BorderSide(color: ForensicTheme.border, width: 1.5)),
                ),
                children: [
                  _buildHeaderCell('JOB ID'),
                  _buildHeaderCell('TARGET DEVICE'),
                  _buildHeaderCell('PROTOCOL'),
                  _buildHeaderCell('PROGRESS'),
                  _buildHeaderCell('STATUS'),
                  _buildHeaderCell('ACTIONS', alignRight: true),
                ],
              ),
              
              // Data Rows
              ...displayedJobs.map((job) {
                return TableRow(
                  decoration: const BoxDecoration(
                    border: Border(bottom: BorderSide(color: ForensicTheme.border, width: 1)),
                  ),
                  children: [
                    _buildTextCell(job['jobId'], isJobId: true),
                    _buildTextCell(job['targetDevice']),
                    _buildTextCell(job['protocol'], isSecondary: true),
                    _buildProgressCell(job['progress']),
                    _buildStatusCell(job['status']),
                    _buildActionCell(),
                  ],
                );
              }),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildHeaderCell(String label, {bool alignRight = false}) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12, top: 4),
      child: Text(
        label,
        textAlign: alignRight ? TextAlign.right : TextAlign.left,
        style: const TextStyle(
          color: ForensicTheme.textSecondary,
          fontSize: 9,
          fontWeight: FontWeight.bold,
          letterSpacing: 1.5,
        ),
      ),
    );
  }

  Widget _buildTextCell(String text, {bool isJobId = false, bool isSecondary = false}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 16),
      child: Text(
        text,
        style: TextStyle(
          color: isJobId ? ForensicTheme.primary : (isSecondary ? ForensicTheme.textSecondary : Colors.white),
          fontSize: 11,
          fontFamily: isJobId ? 'JetBrains Mono' : 'Inter',
          fontWeight: isJobId ? FontWeight.bold : FontWeight.normal,
        ),
      ),
    );
  }

  Widget _buildProgressCell(double progress) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 8),
      child: Row(
        children: [
          Expanded(
            child: ClipRRect(
              borderRadius: BorderRadius.circular(4),
              child: SizedBox(
                height: 6,
                child: LinearProgressIndicator(
                  value: progress,
                  backgroundColor: ForensicTheme.border.withValues(alpha: 0.5),
                  color: ForensicTheme.primary,
                ),
              ),
            ),
          ),
          const SizedBox(width: 12),
          Text(
            '${(progress * 100).toInt()}%',
            style: const TextStyle(
              color: Colors.white,
              fontSize: 10,
              fontFamily: 'JetBrains Mono',
              fontWeight: FontWeight.bold,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildStatusCell(String status) {
    Color badgeColor;
    Color textColor;

    switch (status) {
      case 'COMPLETED':
        badgeColor = ForensicTheme.success.withValues(alpha: 0.12);
        textColor = ForensicTheme.success;
        break;
      case 'PROCESSING':
      case 'RUNNING':
        badgeColor = const Color(0xFF2979FF).withValues(alpha: 0.12);
        textColor = const Color(0xFF2979FF);
        break;
      case 'QUEUED':
      default:
        badgeColor = ForensicTheme.textSecondary.withValues(alpha: 0.12);
        textColor = ForensicTheme.textSecondary;
        break;
    }

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 16),
      child: UnconstrainedBox(
        alignment: Alignment.centerLeft,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
          decoration: BoxDecoration(
            color: badgeColor,
            borderRadius: BorderRadius.circular(4),
            border: Border.all(color: textColor.withValues(alpha: 0.3)),
          ),
          child: Text(
            status,
            style: TextStyle(
              color: textColor,
              fontSize: 8,
              fontWeight: FontWeight.bold,
              letterSpacing: 1,
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildActionCell() {
    return const Padding(
      padding: EdgeInsets.symmetric(vertical: 16),
      child: Align(
        alignment: Alignment.centerRight,
        child: Icon(
          LucideIcons.chevronRight,
          color: ForensicTheme.textSecondary,
          size: 14,
        ),
      ),
    );
  }
}
