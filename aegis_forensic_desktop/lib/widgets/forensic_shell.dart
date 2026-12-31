import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../providers/navigation_provider.dart';
import '../providers/forensic_providers.dart';
import '../models/forensic_models.dart';

class ForensicShell extends ConsumerWidget {
  final Widget child;
  final String activeRoute;

  const ForensicShell({
    super.key,
    required this.child,
    this.activeRoute = 'DASHBOARD',
  });

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final currentView = ref.watch(navigationProvider);
    final telemetryAsync = ref.watch(telemetryProvider);
    final health = ref.watch(systemHealthProvider);

    return Scaffold(
      body: Row(
        children: [
          _buildSidebar(context, ref, currentView, telemetryAsync.valueOrNull, health),
          Expanded(
            child: Column(
              children: [
                _buildHeader(context),
                Expanded(child: child),
                _buildFooter(context, telemetryAsync.valueOrNull, health),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSidebar(BuildContext context, WidgetRef ref, ForensicView currentView, TelemetryData? telemetry, SystemHealth health) {
    return Container(
      width: 240,
      decoration: const BoxDecoration(
        color: ForensicTheme.background,
        border: Border(right: BorderSide(color: ForensicTheme.border)),
      ),
      child: Column(
        children: [
          _buildNodeIndicator(),
          Expanded(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(vertical: 20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _buildSectionHeader('FORENSIC NODE'),
                  _buildNavItem(ref, LucideIcons.layoutDashboard, 'DASHBOARD', currentView == ForensicView.dashboard, () => ref.read(navigationProvider.notifier).state = ForensicView.dashboard),
                  _buildNavItem(ref, LucideIcons.search, 'ACTIVE SCANS', currentView == ForensicView.scans, () => ref.read(navigationProvider.notifier).state = ForensicView.scans),
                  _buildNavItem(ref, LucideIcons.archive, 'ARTIFACTS', currentView == ForensicView.artifacts, () => ref.read(navigationProvider.notifier).state = ForensicView.artifacts),
                  _buildNavItem(ref, LucideIcons.shieldCheck, 'AUDIT TRAIL', currentView == ForensicView.audit, () => ref.read(navigationProvider.notifier).state = ForensicView.audit),
                  _buildNavItem(ref, LucideIcons.settings, 'SETTINGS', currentView == ForensicView.settings, () => ref.read(navigationProvider.notifier).state = ForensicView.settings),
                  const SizedBox(height: 32),
                  _buildHardwareStatus(health),
                  const SizedBox(height: 32),
                  _buildLockdownButton(ref, telemetry?.isLocked ?? false),
                  const SizedBox(height: 20),
                  _buildUserProfile(),
                  _buildTerminateButton(),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildNodeIndicator() {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 20.0),
      child: Row(
        children: [
          // Cut A mark at 32px, dark variant (sidebar is dark)
          const AegisBrandMark(
            size: 32,
            variant: AegisBrandVariant.dark,
            semanticsLabel: 'Aegis Recover logo',
          ),
          const SizedBox(width: 12),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                'AEGIS AI',
                style: TextStyle(
                  color: ForensicTheme.primary,
                  fontWeight: FontWeight.w700,
                  fontSize: 15,
                  letterSpacing: 1.5,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildSectionHeader(String title) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 12.0),
      child: Text(
        title,
        style: ForensicTheme.darkTheme.textTheme.bodyMedium?.copyWith(
          letterSpacing: 2,
          fontWeight: FontWeight.bold,
          color: ForensicTheme.textSecondary.withValues(alpha: 0.5),
        ),
      ),
    );
  }

  Widget _buildNavItem(WidgetRef ref, IconData icon, String label, bool isActive, VoidCallback onTap) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 12.0, vertical: 2.0),
      child: Container(
        decoration: BoxDecoration(
          color: isActive ? ForensicTheme.primary.withValues(alpha: 0.08) : Colors.transparent,
          borderRadius: const BorderRadius.only(topRight: Radius.circular(6), bottomRight: Radius.circular(6)),
          border: isActive ? const Border(left: BorderSide(color: ForensicTheme.primary, width: 3)) : null,
        ),
        child: ListTile(
          leading: Icon(
            icon, 
            color: isActive ? ForensicTheme.primary : ForensicTheme.textSecondary,
            size: 18,
          ),
          title: Text(
            label,
            style: ForensicTheme.darkTheme.textTheme.labelLarge?.copyWith(
              color: isActive ? ForensicTheme.textPrimary : ForensicTheme.textSecondary,
              fontSize: 11,
              letterSpacing: 1.5,
            ),
          ),
          dense: true,
          onTap: onTap,
        ),
      ),
    );
  }

  Widget _buildHardwareStatus(SystemHealth health) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 24.0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _buildSectionHeader('SYSTEM HARDWARE'),
          const SizedBox(height: 8),
          _buildHardwareItem(LucideIcons.cpu, 'CPU-LOAD: ${health.cpuPercent.toStringAsFixed(0)}%'),
          const SizedBox(height: 12),
          _buildHardwareItem(LucideIcons.database, 'MEM-ALLOC: ${health.memoryPercent.toStringAsFixed(0)}%'),
          const SizedBox(height: 12),
          _buildHardwareItem(LucideIcons.hardDrive, 'SSD-NVME: ${health.ssdNvmePercent.toStringAsFixed(0)}%'),
          const SizedBox(height: 12),
          _buildHardwareItem(LucideIcons.cpu, 'AI-TPU: ${health.aiTpuActive ? 'ACTIVE' : 'IDLE'}'),
        ],
      ),
    );
  }

  Widget _buildHardwareItem(IconData icon, String label) {
    return Row(
      children: [
        Icon(icon, color: ForensicTheme.textSecondary, size: 14),
        const SizedBox(width: 12),
        Expanded(
          child: Text(
            label,
            style: ForensicTheme.darkTheme.textTheme.bodyMedium?.copyWith(fontSize: 10, letterSpacing: 1),
            overflow: TextOverflow.ellipsis,
          ),
        ),
      ],
    );
  }

  Widget _buildLockdownButton(WidgetRef ref, bool isLocked) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 24.0),
      child: InkWell(
        onTap: () {
          if (!isLocked) {
            ref.read(apiServiceProvider).engageLockdown(reason: 'MANUAL_OVERRIDE');
          } else {
            ref.read(apiServiceProvider).releaseLockdown(token: 'AEGIS-ADMIN-RELEASE');
          }
        },
        child: Container(
          width: double.infinity,
          height: 48,
          decoration: BoxDecoration(
            color: isLocked ? ForensicTheme.accent : ForensicTheme.accent.withValues(alpha: 0.1),
            borderRadius: BorderRadius.circular(8),
            border: Border.all(color: ForensicTheme.accent.withValues(alpha: 0.5)),
          ),
          child: Center(
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(isLocked ? LucideIcons.unlock : LucideIcons.alertTriangle, 
                  color: isLocked ? Colors.white : ForensicTheme.accent, size: 16),
                const SizedBox(width: 12),
                Text(
                  isLocked ? 'RELEASE LOCK' : 'LOCKDOWN',
                  style: ForensicTheme.darkTheme.textTheme.labelLarge?.copyWith(
                    color: isLocked ? Colors.white : ForensicTheme.accent,
                    fontWeight: FontWeight.w900,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildUserProfile() {
    return Padding(
      padding: const EdgeInsets.all(24.0),
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: ForensicTheme.surface,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: ForensicTheme.border),
        ),
        child: Row(
          children: [
            CircleAvatar(
              radius: 14,
              backgroundColor: ForensicTheme.border,
              child: const Text('AD', style: TextStyle(fontSize: 10, color: ForensicTheme.textSecondary)),
            ),
            const SizedBox(width: 12),
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'ADMIN NODE',
                  style: ForensicTheme.darkTheme.textTheme.bodyLarge?.copyWith(fontSize: 10, fontWeight: FontWeight.bold),
                ),
                Text(
                  'admin@aegis.io',
                  style: ForensicTheme.darkTheme.textTheme.bodyMedium?.copyWith(fontSize: 9),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildTerminateButton() {
    return Padding(
      padding: const EdgeInsets.only(left: 24.0, bottom: 24.0),
      child: TextButton.icon(
        onPressed: () {},
        icon: const Icon(LucideIcons.logOut, size: 14, color: ForensicTheme.textSecondary),
        label: Text(
          'TERMINATE SESSION',
          style: ForensicTheme.darkTheme.textTheme.bodyMedium?.copyWith(fontSize: 10, letterSpacing: 1),
        ),
      ),
    );
  }

  Widget _buildHeader(BuildContext context) {
    if (activeRoute == 'FORENSIC SCAN QUEUE' || activeRoute == 'ARTIFACT REPOSITORY') {
      return const SizedBox.shrink();
    }
    return Container(
      height: 70,
      padding: const EdgeInsets.symmetric(horizontal: 24),
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: ForensicTheme.border)),
      ),
      child: Row(
        children: [
          const Icon(LucideIcons.chevronRight, color: ForensicTheme.primary, size: 20),
          const SizedBox(width: 12),
          Flexible(
            flex: 0,
            child: Text(
              activeRoute,
              style: ForensicTheme.darkTheme.textTheme.headlineMedium?.copyWith(fontSize: 16),
              overflow: TextOverflow.ellipsis,
            ),
          ),
          const Spacer(),
          Flexible(
            child: Row(
              mainAxisAlignment: MainAxisAlignment.end,
              mainAxisSize: MainAxisSize.min,
              children: [
                _buildHeaderInfo(LucideIcons.fingerprint, '0x8F2A...E911'),
                const SizedBox(width: 24),
                _buildHeaderInfo(LucideIcons.shieldCheck, 'GDPR / HIPAA / CJIS'),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildHeaderInfo(IconData icon, String label) {
    return Row(
      children: [
        Icon(icon, color: ForensicTheme.primary, size: 14),
        const SizedBox(width: 8),
        Text(
          label,
          style: ForensicTheme.darkTheme.textTheme.bodyMedium?.copyWith(fontSize: 10, letterSpacing: 1),
        ),
      ],
    );
  }

  Widget _buildFooter(BuildContext context, TelemetryData? telemetry, SystemHealth health) {
    final isOnline = telemetry != null && telemetry.health != 'OFFLINE';
    
    return Container(
      height: 40,
      padding: const EdgeInsets.symmetric(horizontal: 24),
      decoration: const BoxDecoration(
        color: Color(0xFF0D0D0D),
        border: Border(top: BorderSide(color: ForensicTheme.border)),
      ),
      child: Row(
        children: [
          const Icon(LucideIcons.lock, color: ForensicTheme.textSecondary, size: 12),
          const SizedBox(width: 8),
          Text(
            'ENCRYPTION ENGINE: ES-256-GCM_V4.1',
            style: ForensicTheme.darkTheme.textTheme.bodyMedium?.copyWith(fontSize: 9),
          ),
          const Spacer(),
          Icon(LucideIcons.activity, color: isOnline ? ForensicTheme.success : ForensicTheme.accent, size: 12),
          const SizedBox(width: 8),
          Text(
            isOnline ? 'NETWORK_LINK: STABLE // ${health.diskIoMbs.toStringAsFixed(1)} MB/S' : 'NETWORK_LINK: DISCONNECTED',
            style: ForensicTheme.darkTheme.textTheme.bodyMedium?.copyWith(
              color: isOnline ? ForensicTheme.success : ForensicTheme.accent, 
              fontSize: 9,
            ),
          ),
          const SizedBox(width: 32),
          Text(
            'LOCAL_CLUSTER: NODE_7 (ACTIVE)',
            style: ForensicTheme.darkTheme.textTheme.bodyMedium?.copyWith(fontSize: 9),
          ),
        ],
      ),
    );
  }
}
