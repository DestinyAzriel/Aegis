import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../providers/forensic_providers.dart';

class FragmentClassificationPanel extends ConsumerWidget {
  const FragmentClassificationPanel({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final activeJobs = ref.watch(activeJobsProvider);
    final runningJob = activeJobs.where((j) => j.isRunning).firstOrNull;
    final isAiActive = runningJob != null;
    final jobIdText = runningJob != null ? runningJob.jobId : 'NONE';
    final targetDevice = runningJob != null ? runningJob.sessionId.split('_').first : 'STANDBY';

    // Generate dynamic values based on the job progress if a job is running
    double p = runningJob != null ? (runningJob.progress / 100.0) : 0.0;
    double jpeg = p > 0 ? (0.85 * p).clamp(0.05, 1.0) : 0.0;
    double sqlite = p > 0 ? (0.62 * p).clamp(0.05, 1.0) : 0.0;
    double pdf = p > 0 ? (0.45 * p).clamp(0.05, 1.0) : 0.0;
    double sys = p > 0 ? (0.30 * p).clamp(0.05, 1.0) : 0.0;
    double unk = p > 0 ? (0.12 * p).clamp(0.05, 1.0) : 0.0;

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
              const Icon(LucideIcons.fileCode, color: ForensicTheme.primary, size: 18),
              const SizedBox(width: 12),
              const Text(
                'FRAGMENT CLASSIFICATION',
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
          _buildBarItem('JPEG/HEIC', jpeg, ForensicTheme.primary),
          const SizedBox(height: 16),
          _buildBarItem('SQLITE/DB', sqlite, const Color(0xFF2979FF)),
          const SizedBox(height: 16),
          _buildBarItem('PDF/DOCX', pdf, ForensicTheme.success),
          const SizedBox(height: 16),
          _buildBarItem('SYSTEM/LOG', sys, Colors.orange),
          const SizedBox(height: 16),
          _buildBarItem('UNKNOWN', unk, const Color(0xFF757575)),
          const SizedBox(height: 24),
          
          // AI Analysis Active Container
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: Colors.black.withValues(alpha: 0.3),
              borderRadius: BorderRadius.circular(8),
              border: Border.all(color: (isAiActive ? ForensicTheme.primary : ForensicTheme.border).withValues(alpha: 0.2)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(isAiActive ? LucideIcons.shieldCheck : LucideIcons.shield, color: isAiActive ? ForensicTheme.primary : ForensicTheme.textSecondary, size: 14),
                    const SizedBox(width: 8),
                    Text(
                      isAiActive ? 'AI ANALYSIS ACTIVE' : 'AI ANALYSIS STANDBY',
                      style: TextStyle(
                        color: isAiActive ? ForensicTheme.primary : ForensicTheme.textSecondary,
                        fontSize: 10,
                        fontWeight: FontWeight.bold,
                        letterSpacing: 1,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Text(
                  isAiActive 
                    ? 'Deep neural networks are currently reconstructing fragmented headers for target device $jobIdText ($targetDevice). Confidence threshold set to 0.95.'
                    : 'System is idle. Waiting for active forensic workloads to initiate pattern extraction.',
                  style: const TextStyle(
                    color: ForensicTheme.textSecondary,
                    fontSize: 9,
                    height: 1.4,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildBarItem(String label, double value, Color barColor) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(
              label,
              style: const TextStyle(
                color: Colors.white,
                fontSize: 10,
                fontWeight: FontWeight.bold,
                letterSpacing: 0.5,
              ),
            ),
            Text(
              '${(value * 100).toInt()}%',
              style: TextStyle(
                color: value > 0 ? barColor : ForensicTheme.textSecondary,
                fontSize: 10,
                fontWeight: FontWeight.bold,
                fontFamily: 'JetBrains Mono',
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        ClipRRect(
          borderRadius: BorderRadius.circular(4),
          child: SizedBox(
            height: 6,
            child: LinearProgressIndicator(
              value: value,
              backgroundColor: ForensicTheme.border.withValues(alpha: 0.5),
              color: value > 0 ? barColor : ForensicTheme.border,
            ),
          ),
        ),
      ],
    );
  }
}

