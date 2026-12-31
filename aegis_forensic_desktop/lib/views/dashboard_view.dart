import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../widgets/telemetry_card.dart';
import '../providers/forensic_providers.dart';
import '../models/forensic_models.dart';
import '../widgets/live_telemetry_chart.dart';
import '../widgets/fragment_classification_panel.dart';
import '../widgets/active_scans_table.dart';

class DashboardView extends ConsumerWidget {
  const DashboardView({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final telemetryAsync = ref.watch(telemetryProvider);
    final health = ref.watch(systemHealthProvider);
    final backendAsync = ref.watch(backendOnlineProvider);
    final artifactsAsync = ref.watch(artifactsProvider);

    return telemetryAsync.when(
      data: (telemetry) {
        final isOnline = backendAsync.valueOrNull ?? false;
        final artifacts = artifactsAsync.valueOrNull ?? [];

        return Stack(
          children: [
            SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _buildConnectionBanner(isOnline, telemetry.isLocked),
                  const SizedBox(height: 16),
                  // Part 1: Telemetry Control Metrics Grid
                  _buildTelemetryControlHeader(),
                  const SizedBox(height: 20),
                  _buildMetricsRow(health, telemetry.isAdmin, artifacts),
                  const SizedBox(height: 24),
                  
                  // Part 2: Live Telemetry & Fragment Classification Row
                  _buildMiddleSection(context),
                  const SizedBox(height: 24),
                  
                  // Part 3: Active Scans & Forensic Jobs WORKLOAD Table
                  const ActiveScansTable(),
                ],
              ),
            ),
            if (telemetry.isLocked)
              _buildLockdownOverlay(),
          ],
        );
      },
      loading: () => const Center(child: CircularProgressIndicator(color: ForensicTheme.primary)),
      error: (error, stack) => _buildOfflineState(),
    );
  }

  Widget _buildTelemetryControlHeader() {
    return Row(
      children: [
        Container(
          width: 6,
          height: 6,
          decoration: const BoxDecoration(
            color: ForensicTheme.primary,
            shape: BoxShape.circle,
          ),
        ),
        const SizedBox(width: 8),
        const Text(
          'TELEMETRY CONTROL',
          style: TextStyle(
            color: Colors.white,
            fontSize: 14,
            fontWeight: FontWeight.bold,
            letterSpacing: 2.0,
          ),
        ),
      ],
    );
  }

  Widget _buildMetricsRow(SystemHealth health, bool isAdmin, List<ForensicArtifact> artifacts) {
    final validArtifacts = artifacts.where((a) => a.mlConfidence > 0).toList();
    final double avgAccuracy = validArtifacts.isEmpty 
        ? 98.4 
        : (validArtifacts.map((a) => a.mlConfidence).reduce((a, b) => a + b) / validArtifacts.length) * 100;

    return Row(
      children: [
        Expanded(
          child: TelemetryCard(
            label: 'Disk Throughput',
            value: '${health.diskIoMbs.toStringAsFixed(1)} MB/s',
            subtext: 'vs last job',
            icon: LucideIcons.activity,
            color: ForensicTheme.primary,
            trend: '↗ 14.2%',
            isTrendPositive: true,
          ),
        ),
        const SizedBox(width: 16),
        Expanded(
          child: TelemetryCard(
            label: 'AI Repair Accuracy',
            value: '${avgAccuracy.toStringAsFixed(1)}%',
            subtext: 'confidence',
            icon: LucideIcons.cpu,
            color: ForensicTheme.primary,
            trend: validArtifacts.isEmpty ? '↗ 0.5%' : '↗ ${(avgAccuracy - 90).abs().toStringAsFixed(1)}%',
            isTrendPositive: true,
          ),
        ),
        const SizedBox(width: 16),
        Expanded(
          child: TelemetryCard(
            label: 'Total Artifacts',
            value: artifacts.length.toString(),
            subtext: 'recovered',
            icon: LucideIcons.database,
            color: ForensicTheme.primary,
            trend: '↗ ${artifacts.length * 10}%',
            isTrendPositive: true,
          ),
        ),
        const SizedBox(width: 16),
        Expanded(
          child: TelemetryCard(
            label: 'Cluster Load',
            value: '${health.cpuPercent.toStringAsFixed(0)}%',
            subtext: 'node utilization',
            icon: LucideIcons.zap,
            color: ForensicTheme.primary,
            trend: '↘ 12%',
            isTrendPositive: false,
          ),
        ),
      ],
    );
  }

  Widget _buildMiddleSection(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        bool isNarrow = constraints.maxWidth < 900;

        if (!isNarrow) {
          return Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: const [
              Expanded(flex: 2, child: LiveTelemetryChart()),
              SizedBox(width: 24),
              Expanded(flex: 1, child: FragmentClassificationPanel()),
            ],
          );
        } else {
          return Column(
            children: const [
              LiveTelemetryChart(),
              SizedBox(height: 24),
              FragmentClassificationPanel(),
            ],
          );
        }
      },
    );
  }

  Widget _buildLockdownOverlay() {
    return Positioned.fill(
      child: Container(
        color: ForensicTheme.accent.withValues(alpha: 0.05),
        child: BackdropFilter(
          filter: ColorFilter.mode(ForensicTheme.accent.withAlpha(20), BlendMode.srcATop),
          child: Center(
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 40, vertical: 30),
              decoration: BoxDecoration(
                color: Colors.black,
                border: Border.all(color: ForensicTheme.accent, width: 2),
                borderRadius: BorderRadius.circular(12),
                boxShadow: [
                  BoxShadow(color: ForensicTheme.accent.withValues(alpha: 0.3), blurRadius: 40, spreadRadius: 10),
                ],
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(LucideIcons.shieldAlert, color: ForensicTheme.accent, size: 64),
                  const SizedBox(height: 24),
                  const Text(
                    'EMERGENCY LOCKDOWN',
                    style: TextStyle(color: ForensicTheme.accent, fontSize: 24, fontWeight: FontWeight.w900, letterSpacing: 4),
                  ),
                  const SizedBox(height: 12),
                  const Text(
                    'UNAUTHORIZED ACCESS DETECTED OR MANUAL OVERRIDE ENGAGED',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.bold, letterSpacing: 1.5),
                  ),
                  const SizedBox(height: 32),
                  const Text(
                    'ALL SCANNING THREADS FROZEN\nI/O CHANNELS TERMINATED',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: ForensicTheme.textSecondary, fontSize: 10, letterSpacing: 2),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildConnectionBanner(bool isOnline, bool isLocked) {
    if (isLocked) {
      return Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
        decoration: BoxDecoration(
          color: ForensicTheme.accent.withValues(alpha: 0.15),
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: ForensicTheme.accent.withValues(alpha: 0.5)),
        ),
        child: Row(
          children: [
            const Icon(LucideIcons.alertTriangle, color: ForensicTheme.accent, size: 16),
            const SizedBox(width: 12),
            const Text('SYSTEM LOCKDOWN ACTIVE — ALL I/O SUSPENDED',
              style: TextStyle(color: ForensicTheme.accent, fontSize: 11, fontWeight: FontWeight.bold, letterSpacing: 1.5)),
          ],
        ),
      );
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      decoration: BoxDecoration(
        color: (isOnline ? ForensicTheme.success : Colors.orange).withValues(alpha: 0.1),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: (isOnline ? ForensicTheme.success : Colors.orange).withValues(alpha: 0.4)),
      ),
      child: Row(
        children: [
          Icon(isOnline ? LucideIcons.wifi : LucideIcons.wifiOff,
            color: isOnline ? ForensicTheme.success : Colors.orange, size: 14),
          const SizedBox(width: 12),
          Text(
            isOnline ? 'BACKEND ENGINE: CONNECTED — PORT 8002' : 'BACKEND ENGINE: CONNECTING...',
            style: TextStyle(
              color: isOnline ? ForensicTheme.success : Colors.orange,
              fontSize: 10, fontWeight: FontWeight.bold, letterSpacing: 1.5,
            ),
          ),
          const Spacer(),
          if (isOnline)
            const Text('LIVE', style: TextStyle(color: ForensicTheme.success, fontSize: 9, fontWeight: FontWeight.w900, letterSpacing: 2)),
        ],
      ),
    );
  }

  Widget _buildOfflineState() {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const Icon(LucideIcons.wifiOff, color: ForensicTheme.accent, size: 48),
          const SizedBox(height: 24),
          const Text('BACKEND OFFLINE', style: TextStyle(color: ForensicTheme.accent, fontSize: 18, fontWeight: FontWeight.bold, letterSpacing: 2)),
          const SizedBox(height: 12),
          const Text('Start the backend: python -m src.service.server', style: TextStyle(color: ForensicTheme.textSecondary, fontSize: 12)),
        ],
      ),
    );
  }
}
