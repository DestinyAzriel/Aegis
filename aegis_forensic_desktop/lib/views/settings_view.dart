import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import 'package:file_picker/file_picker.dart';
import '../providers/forensic_providers.dart';
import '../models/forensic_models.dart';

class SettingsView extends ConsumerStatefulWidget {
  const SettingsView({super.key});

  @override
  ConsumerState<SettingsView> createState() => _SettingsViewState();
}

class _SettingsViewState extends ConsumerState<SettingsView> {
  late TextEditingController _hostController;
  late TextEditingController _portController;
  late TextEditingController _artifactsController;
  late TextEditingController _reportsController;
  late TextEditingController _restoredController;
  late TextEditingController _investigatorController;
  late TextEditingController _nodeLabelController;
  late TextEditingController _maxSizeController;
  late TextEditingController _currentPinController;
  late TextEditingController _newPinController;
  late TextEditingController _confirmPinController;

  String _activeTab = 'IDENTITY';
  ForensicSettings? _pendingSettings;
  bool _isSaving = false;

  @override
  void initState() {
    super.initState();
    _hostController = TextEditingController();
    _portController = TextEditingController();
    _artifactsController = TextEditingController();
    _reportsController = TextEditingController();
    _restoredController = TextEditingController();
    _investigatorController = TextEditingController();
    _nodeLabelController = TextEditingController();
    _maxSizeController = TextEditingController();
    _currentPinController = TextEditingController();
    _newPinController = TextEditingController();
    _confirmPinController = TextEditingController();
  }

  @override
  void dispose() {
    _hostController.dispose();
    _portController.dispose();
    _artifactsController.dispose();
    _reportsController.dispose();
    _restoredController.dispose();
    _investigatorController.dispose();
    _nodeLabelController.dispose();
    _maxSizeController.dispose();
    _currentPinController.dispose();
    _newPinController.dispose();
    _confirmPinController.dispose();
    super.dispose();
  }

  void _syncControllers(ForensicSettings settings) {
    if (_pendingSettings == null) {
      _pendingSettings = settings;
      _hostController.text = settings.backendHost;
      _portController.text = settings.backendPort.toString();
      _artifactsController.text = settings.artifactsDir;
      _reportsController.text = settings.reportsDir;
      _restoredController.text = settings.restoredDir;
      _investigatorController.text = settings.investigatorName;
      _nodeLabelController.text = settings.nodeLabel;
      _maxSizeController.text = settings.maxArtifactSizeMb.toString();
    }
  }

  @override
  Widget build(BuildContext context) {
    final settingsAsync = ref.watch(settingsProvider);

    return Scaffold(
      backgroundColor: Colors.transparent,
      body: settingsAsync.when(
        data: (settings) {
          _syncControllers(settings);
          return _buildContent(context, _pendingSettings!);
        },
        loading: () => const Center(child: CircularProgressIndicator(color: ForensicTheme.primary)),
        error: (e, s) => Center(child: Text('Error: $e', style: const TextStyle(color: ForensicTheme.error))),
      ),
    );
  }

  Widget _buildContent(BuildContext context, ForensicSettings settings) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Left Category Selection Panel
        _buildCategorySidebar(),
        
        // Divider
        Container(
          width: 1,
          color: ForensicTheme.border,
        ),
        
        // Right Parameter Configuration Panel
        Expanded(
          child: Column(
            children: [
              Expanded(
                child: SingleChildScrollView(
                  padding: const EdgeInsets.all(32),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _buildHeader(),
                      const SizedBox(height: 24),
                      _buildActiveTabContent(settings),
                    ],
                  ),
                ),
              ),
              // Floating Save Footer
              _buildStickyFooter(),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildCategorySidebar() {
    return Container(
      width: 250,
      color: Colors.black.withValues(alpha: 0.2),
      padding: const EdgeInsets.symmetric(vertical: 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Padding(
            padding: EdgeInsets.symmetric(horizontal: 24, vertical: 12),
            child: Text(
              'HARDENING CATEGORIES',
              style: TextStyle(
                color: ForensicTheme.textMuted,
                fontSize: 9,
                fontWeight: FontWeight.bold,
                letterSpacing: 1.5,
              ),
            ),
          ),
          const SizedBox(height: 12),
          _buildSidebarTab('IDENTITY', 'STATION IDENTITY', LucideIcons.user),
          _buildSidebarTab('STORAGE', 'SECURE DIRECTORIES', LucideIcons.folder),
          _buildSidebarTab('INTEGRITY', 'EVIDENCE INTEGRITY', LucideIcons.shieldCheck),
          _buildSidebarTab('HARDENING', 'OPSEC & WIPING', LucideIcons.lock),
          _buildSidebarTab('ENGINE', 'RECOVERY ENGINE', LucideIcons.cpu),
          _buildSidebarTab('PASSCODE', 'ACCESS OVERRIDES', LucideIcons.key),
        ],
      ),
    );
  }

  Widget _buildSidebarTab(String key, String label, IconData icon) {
    final isSelected = _activeTab == key;
    return InkWell(
      onTap: () => setState(() => _activeTab = key),
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
        decoration: BoxDecoration(
          border: Border(
            left: BorderSide(
              color: isSelected ? ForensicTheme.primary : Colors.transparent,
              width: 3,
            ),
          ),
          color: isSelected ? ForensicTheme.primary.withValues(alpha: 0.04) : Colors.transparent,
        ),
        child: Row(
          children: [
            Icon(
              icon,
              color: isSelected ? ForensicTheme.primary : ForensicTheme.textMuted,
              size: 16,
            ),
            const SizedBox(width: 16),
            Text(
              label,
              style: TextStyle(
                color: isSelected ? Colors.white : ForensicTheme.textSecondary,
                fontSize: 11,
                fontWeight: FontWeight.bold,
                letterSpacing: 0.5,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildHeader() {
    String subTitle = 'STATION & SYSTEM SETTINGS';
    switch (_activeTab) {
      case 'IDENTITY':
        subTitle = 'STATION CONFIGURATION & FORENSIC HOST DETAILS';
        break;
      case 'STORAGE':
        subTitle = 'SECURE CASE PATHS & REPORT STORAGE CHANNELS';
        break;
      case 'INTEGRITY':
        subTitle = 'EVIDENCE PROTECTION, WRITE-BLOCKING & CRYPTO SEALS';
        break;
      case 'HARDENING':
        subTitle = 'OPSEC Hardening, AUTO TIMEOUTS & COMPLIANT SHREDDING';
        break;
      case 'ENGINE':
        subTitle = 'DEEP CARVER PARAMS, SECTOR MAPS & ML CLASS THRESHOLDS';
        break;
      case 'PASSCODE':
        subTitle = 'HARDWARE LOCKDOWN PROTOCOLS & PASSCODE OVERRIDES';
        break;
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          _activeTab,
          style: const TextStyle(color: ForensicTheme.primary, fontSize: 22, fontWeight: FontWeight.w900, letterSpacing: 2.5),
        ),
        const SizedBox(height: 4),
        Text(
          subTitle,
          style: const TextStyle(color: ForensicTheme.textMuted, fontSize: 10, fontWeight: FontWeight.bold, letterSpacing: 0.5),
        ),
        const SizedBox(height: 16),
        const Divider(color: ForensicTheme.border),
      ],
    );
  }

  Widget _buildActiveTabContent(ForensicSettings settings) {
    switch (_activeTab) {
      case 'IDENTITY':
        return _buildIdentityTab(settings);
      case 'STORAGE':
        return _buildStorageTab(settings);
      case 'INTEGRITY':
        return _buildIntegrityTab(settings);
      case 'HARDENING':
        return _buildHardeningTab(settings);
      case 'ENGINE':
        return _buildEngineTab(settings);
      case 'PASSCODE':
        return _buildPasscodeTab(settings);
      default:
        return const SizedBox();
    }
  }

  Widget _buildIdentityTab(ForensicSettings settings) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionHeader('STATION DEFINITIONS'),
        const SizedBox(height: 16),
        _buildTextField('INVESTIGATOR NAME', _investigatorController, icon: LucideIcons.user, onChanged: (v) => _pendingSettings = _pendingSettings?.copyWith(investigatorName: v)),
        _buildTextField('NODE LABEL IDENTIFIER', _nodeLabelController, icon: LucideIcons.tag, onChanged: (v) => _pendingSettings = _pendingSettings?.copyWith(nodeLabel: v)),
        
        const SizedBox(height: 24),
        _buildSectionHeader('NETWORK CORES'),
        const SizedBox(height: 16),
        Row(
          children: [
            Expanded(child: _buildTextField('BACKEND REST HOST', _hostController, icon: LucideIcons.globe, onChanged: (v) => _pendingSettings = _pendingSettings?.copyWith(backendHost: v))),
            const SizedBox(width: 16),
            Expanded(child: _buildTextField('BACKEND REST PORT', _portController, icon: LucideIcons.hash, isNumber: true, onChanged: (v) => _pendingSettings = _pendingSettings?.copyWith(backendPort: int.tryParse(v) ?? 8002))),
          ],
        ),
        const SizedBox(height: 12),
        ElevatedButton.icon(
          onPressed: _testConnection,
          icon: const Icon(LucideIcons.plug, size: 14),
          label: const Text('TEST API REST NODE HEALTH', style: TextStyle(fontSize: 10, fontWeight: FontWeight.bold)),
          style: ElevatedButton.styleFrom(
            backgroundColor: ForensicTheme.primary.withValues(alpha: 0.06), 
            foregroundColor: ForensicTheme.primary,
            side: const BorderSide(color: ForensicTheme.primary, width: 0.5),
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
          ),
        ),
      ],
    );
  }

  Widget _buildStorageTab(ForensicSettings settings) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionHeader('STATION CASE STORAGE DIRECTORIES'),
        const SizedBox(height: 16),
        _buildPathField('ARTIFACTS DIRECTORY (Ingestion)', _artifactsController, (v) => _pendingSettings = _pendingSettings?.copyWith(artifactsDir: v)),
        _buildPathField('REPORTS DIRECTORY (Compliance Logs)', _reportsController, (v) => _pendingSettings = _pendingSettings?.copyWith(reportsDir: v)),
        _buildPathField('RESTORED FILES DIRECTORY (Carved Items)', _restoredController, (v) => _pendingSettings = _pendingSettings?.copyWith(restoredDir: v)),
      ],
    );
  }

  Widget _buildIntegrityTab(ForensicSettings settings) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionHeader('PROTECTION LOCKS'),
        const SizedBox(height: 16),
        
        // Software Write-block widget
        Container(
          padding: const EdgeInsets.all(20),
          decoration: BoxDecoration(
            color: settings.enforceWriteBlock ? ForensicTheme.success.withValues(alpha: 0.03) : Colors.black.withValues(alpha: 0.3),
            borderRadius: BorderRadius.circular(8),
            border: Border.all(color: settings.enforceWriteBlock ? ForensicTheme.success.withValues(alpha: 0.3) : ForensicTheme.border),
          ),
          child: Row(
            children: [
              Icon(
                settings.enforceWriteBlock ? LucideIcons.shieldCheck : LucideIcons.shieldAlert,
                color: settings.enforceWriteBlock ? ForensicTheme.success : ForensicTheme.error,
                size: 28,
              ),
              const SizedBox(width: 20),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'ENFORCE SOFTWARE WRITE-BLOCKER',
                      style: TextStyle(
                        color: settings.enforceWriteBlock ? ForensicTheme.success : Colors.white,
                        fontSize: 12,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    const SizedBox(height: 4),
                    const Text(
                      'Locks raw drive handles in read-only mode, guaranteeing that no writes can occur on physical target media.',
                      style: TextStyle(color: ForensicTheme.textMuted, fontSize: 10),
                    ),
                  ],
                ),
              ),
              Switch(
                value: settings.enforceWriteBlock,
                activeTrackColor: ForensicTheme.success,
                onChanged: (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(enforceWriteBlock: v)),
              ),
            ],
          ),
        ),
        
        const SizedBox(height: 24),
        _buildSectionHeader('COMPLIANCE ALIGNMENTS'),
        const SizedBox(height: 16),
        
        _buildDropdownField<String>(
          label: 'REGULATORY COMPLIANCE STANDARD',
          value: settings.complianceStandard,
          items: const {
            'ISO_27037': 'ISO/IEC 27037 (Digital Evidence Handling Guidelines)',
            'NIST_800_88': 'NIST SP 800-88 R1 (Media Sanitization Guidelines)',
            'CUSTOM': 'Custom/Internal Corporate Hardening Policies',
          },
          onChanged: (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(complianceStandard: v)),
        ),
        
        const SizedBox(height: 24),
        _buildSectionHeader('CRYPTOGRAPHIC CHECKSUMS'),
        const SizedBox(height: 16),
        
        _buildDropdownField<String>(
          label: 'EVIDENCE INTEGRITY HASH ALGORITHM',
          value: settings.defaultHashAlgorithm,
          items: const {
            'SHA-256': 'SHA-256 (Secure & Recommended)',
            'SHA-512': 'SHA-512 (Ultra-Secure & High Precision)',
            'BLAKE3': 'BLAKE3 (High-Speed Cryptographic Hash)',
          },
          onChanged: (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(defaultHashAlgorithm: v)),
        ),
        
        const SizedBox(height: 16),
        _buildSwitch('AUTO-VERIFY CHECKSUMS ON INGESTION', settings.autoVerifyOnIngestion, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(autoVerifyOnIngestion: v))),
      ],
    );
  }

  Widget _buildHardeningTab(ForensicSettings settings) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionHeader('OPSEC POLICY CONTROLS'),
        const SizedBox(height: 16),
        
        _buildSlider('ACTIVE STATION INACTIVITY TIMEOUT (MINUTES)', settings.sessionTimeoutMinutes.toDouble(), 5, 120, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(sessionTimeoutMinutes: v.toInt()))),
        
        const SizedBox(height: 24),
        _buildSectionHeader('SANITIZATION PROTOCOLS'),
        const SizedBox(height: 16),
        
        _buildDropdownField<String>(
          label: 'SECURE SHREDDING & WIPING STANDARD',
          value: settings.wipingStandard,
          items: const {
            'None': 'Quick Delete (No shredding, unsafe)',
            'SinglePass': 'Single-Pass Overwrite (Saves time)',
            'DoD_3Pass': 'DoD 5220.22-M 3-Pass Overwrite (Forensically Sound)',
            'Gutmann_35Pass': 'Gutmann 35-Pass Hardened Shredding (Military-grade)',
          },
          onChanged: (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(wipingStandard: v)),
        ),
        
        const SizedBox(height: 24),
        _buildSectionHeader('NETWORK ISOLATION'),
        const SizedBox(height: 16),
        
        _buildSwitch('AIR-GAPPED OPERATION STERILE MODE', settings.airGappedMode, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(airGappedMode: v))),
        const Padding(
          padding: EdgeInsets.symmetric(horizontal: 8.0),
          child: Text(
            'Enforcing Sterile Air-Gapped Mode completely disables outgoing telemetry, web dashboard sync, and Linode cluster discovery to isolate the workspace.',
            style: TextStyle(color: ForensicTheme.textMuted, fontSize: 9, height: 1.3),
          ),
        ),
      ],
    );
  }

  Widget _buildEngineTab(ForensicSettings settings) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionHeader('ML CLASSIFIER CONTROLS'),
        const SizedBox(height: 16),
        
        _buildSlider('NEURAL NETWORK CLASSIFICATION CONFIDENCE', settings.mlConfidenceThreshold, 0.50, 0.95, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(mlConfidenceThreshold: v))),
        const Padding(
          padding: EdgeInsets.symmetric(horizontal: 8.0),
          child: Text(
            'Filters carvings using the raw Neural Classifier confidence rating. Higher bounds filter out noise, lower bounds carve more fragments.',
            style: TextStyle(color: ForensicTheme.textMuted, fontSize: 9, height: 1.3),
          ),
        ),
        
        const SizedBox(height: 24),
        _buildSectionHeader('DEEP CARVER SEGMENT SCAN BOUNDARIES'),
        const SizedBox(height: 16),
        
        _buildSlider('CARVER CHUNK SIZE (KB)', settings.scanChunkKb.toDouble(), 16, 512, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(scanChunkKb: v.toInt()))),
        _buildSlider('MAX CONCURRENT RECOVERY JOBS', settings.maxConcurrentJobs.toDouble(), 1, 4, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(maxConcurrentJobs: v.toInt()))),
        _buildSlider('QUICK SCAN TELEMETRY GAP %', settings.quickScanPct.toDouble(), 5, 50, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(quickScanPct: v.toInt()))),
        
        const SizedBox(height: 24),
        _buildSectionHeader('ANALYSIS MODE OVERRIDES'),
        const SizedBox(height: 16),
        
        _buildSwitch('SCAN MASTER FILE TABLE (MFT)', settings.enableMftScan, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(enableMftScan: v))),
        _buildSwitch('SCAN FILE ALLOCATION TABLE (FAT)', settings.enableFatScan, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(enableFatScan: v))),
        _buildSwitch('ENABLE SECTOR ENTROPY ANALYSIS', settings.enableEntropyAnalysis, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(enableEntropyAnalysis: v))),
        
        if (settings.enableEntropyAnalysis) ...[
          _buildSlider('MINIMUM SECTOR ENTROPY LEVEL', settings.entropyThreshold, 6.0, 8.0, (v) => setState(() => _pendingSettings = _pendingSettings?.copyWith(entropyThreshold: v))),
        ],
        
        _buildTextField('MAX PERMITTED INDIVIDUAL ARTIFACT SIZE (MB)', _maxSizeController, isNumber: true, onChanged: (v) => _pendingSettings = _pendingSettings?.copyWith(maxArtifactSizeMb: int.tryParse(v) ?? 500)),
      ],
    );
  }

  Widget _buildPasscodeTab(ForensicSettings settings) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionHeader('SECURITY PIN'),
        const SizedBox(height: 16),
        const Text('CHANGE COMPLIANCE LOCKDOWN OVERRIDE PIN', style: TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.bold, letterSpacing: 0.5)),
        const SizedBox(height: 16),
        Row(
          children: [
            Expanded(child: _buildTextField('CURRENT STAMP PIN', _currentPinController, isPassword: true)),
            const SizedBox(width: 16),
            Expanded(child: _buildTextField('NEW STAMP PIN', _newPinController, isPassword: true)),
            const SizedBox(width: 16),
            Expanded(child: _buildTextField('CONFIRM STAMP PIN', _confirmPinController, isPassword: true)),
          ],
        ),
        const SizedBox(height: 12),
        const Text(
          'This security PIN is required to disarm lockdown protocols or access secure partitions.',
          style: TextStyle(color: ForensicTheme.textMuted, fontSize: 10),
        ),
      ],
    );
  }

  Widget _buildSectionHeader(String title) {
    return Row(
      children: [
        Container(
          width: 4,
          height: 12,
          color: ForensicTheme.primary,
        ),
        const SizedBox(width: 8),
        Text(
          title,
          style: const TextStyle(
            color: Colors.white,
            fontSize: 10,
            fontWeight: FontWeight.bold,
            letterSpacing: 1.0,
          ),
        ),
      ],
    );
  }

  Widget _buildTextField(String label, TextEditingController controller, {IconData? icon, bool isNumber = false, bool isPassword = false, Function(String)? onChanged}) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16.0),
      child: TextField(
        controller: controller,
        obscureText: isPassword,
        keyboardType: isNumber ? TextInputType.number : TextInputType.text,
        onChanged: onChanged,
        style: const TextStyle(color: Colors.white, fontSize: 13, fontFamily: 'JetBrains Mono'),
        decoration: InputDecoration(
          labelText: label,
          labelStyle: const TextStyle(color: ForensicTheme.textMuted, fontSize: 11),
          prefixIcon: icon != null ? Icon(icon, color: ForensicTheme.textMuted, size: 16) : null,
          filled: true,
          fillColor: ForensicTheme.surface,
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(6), borderSide: BorderSide.none),
          enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(6), borderSide: const BorderSide(color: ForensicTheme.border)),
          focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(6), borderSide: const BorderSide(color: ForensicTheme.primary)),
        ),
      ),
    );
  }

  Widget _buildPathField(String label, TextEditingController controller, Function(String) onSelected) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16.0),
      child: Row(
        children: [
          Expanded(child: _buildTextField(label, controller, icon: LucideIcons.folder, onChanged: onSelected)),
          const SizedBox(width: 8),
          Padding(
            padding: const EdgeInsets.only(bottom: 16.0),
            child: SizedBox(
              height: 48,
              child: ElevatedButton(
                onPressed: () async {
                  String? result = await FilePicker.platform.getDirectoryPath();
                  if (result != null) {
                    controller.text = result;
                    onSelected(result);
                    setState(() {});
                  }
                },
                style: ElevatedButton.styleFrom(
                  backgroundColor: ForensicTheme.surface,
                  foregroundColor: ForensicTheme.primary,
                  side: const BorderSide(color: ForensicTheme.border),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
                ),
                child: const Icon(LucideIcons.moreHorizontal, size: 16),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildDropdownField<T>({
    required String label,
    required T value,
    required Map<T, String> items,
    required void Function(T?) onChanged,
  }) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16.0),
      child: DropdownButtonFormField<T>(
        initialValue: value,
        dropdownColor: ForensicTheme.surface,
        style: const TextStyle(color: Colors.white, fontSize: 13, fontFamily: 'JetBrains Mono'),
        decoration: InputDecoration(
          labelText: label,
          labelStyle: const TextStyle(color: ForensicTheme.textMuted, fontSize: 11),
          filled: true,
          fillColor: ForensicTheme.surface,
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(6), borderSide: BorderSide.none),
          enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(6), borderSide: const BorderSide(color: ForensicTheme.border)),
          focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(6), borderSide: const BorderSide(color: ForensicTheme.primary)),
        ),
        items: items.entries.map((e) {
          return DropdownMenuItem<T>(
            value: e.key,
            child: Text(e.value),
          );
        }).toList(),
        onChanged: onChanged,
      ),
    );
  }

  Widget _buildSlider(String label, double value, double min, double max, Function(double) onChanged) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16.0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(label, style: const TextStyle(color: ForensicTheme.textMuted, fontSize: 10, fontWeight: FontWeight.bold)),
              Text(
                value.toStringAsFixed(value % 1 == 0 ? 0 : 2),
                style: const TextStyle(color: ForensicTheme.primary, fontWeight: FontWeight.bold, fontFamily: 'JetBrains Mono', fontSize: 11),
              ),
            ],
          ),
          Slider(
            value: value,
            min: min,
            max: max,
            activeColor: ForensicTheme.primary,
            inactiveColor: ForensicTheme.border,
            onChanged: onChanged,
          ),
        ],
      ),
    );
  }

  Widget _buildSwitch(String label, bool value, Function(bool) onChanged) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12.0),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: const TextStyle(color: ForensicTheme.textSecondary, fontSize: 11, fontWeight: FontWeight.bold)),
          Switch(
            value: value,
            activeTrackColor: ForensicTheme.primary,
            onChanged: onChanged,
          ),
        ],
      ),
    );
  }

  Widget _buildStickyFooter() {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: Colors.black.withValues(alpha: 0.4),
        border: const Border(top: BorderSide(color: ForensicTheme.border)),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.end,
        children: [
          ElevatedButton(
            onPressed: _isSaving ? null : _saveSettings,
            style: ElevatedButton.styleFrom(
              backgroundColor: ForensicTheme.primary,
              foregroundColor: Colors.black,
              padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 20),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
            ),
            child: _isSaving 
              ? const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(color: Colors.black, strokeWidth: 2))
              : const Text('SAVE STATION HARNEDING CONFIGURATION', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 11, letterSpacing: 0.5)),
          ),
        ],
      ),
    );
  }

  Future<void> _testConnection() async {
    final startTime = DateTime.now();
    try {
      final api = ref.read(apiServiceProvider);
      final health = await api.getHealth();
      final duration = DateTime.now().difference(startTime).inMilliseconds;
      if (mounted) {
        final nodeStr = health['workstation'] ?? 'Unknown Rest Node';
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('API REST Node connection nominal: Connected to $nodeStr in $duration ms'), 
            backgroundColor: ForensicTheme.success,
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('REST Node connection failed: check host parameters and server status.'), 
            backgroundColor: ForensicTheme.error,
          ),
        );
      }
    }
  }

  Future<void> _saveSettings() async {
    if (_pendingSettings == null) return;

    // Check PIN change
    if (_newPinController.text.isNotEmpty) {
      final settings = ref.read(settingsProvider).value;
      if (_currentPinController.text != settings?.lockdownPin) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('STAMP CURRENT OVERRIDE PIN MISMATCH'), backgroundColor: ForensicTheme.error)
        );
        return;
      }
      if (_newPinController.text != _confirmPinController.text) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('NEW STAMP PIN AND CONFIRMATION MISMATCH'), backgroundColor: ForensicTheme.error)
        );
        return;
      }
      _pendingSettings = _pendingSettings?.copyWith(lockdownPin: _newPinController.text);
    }

    setState(() => _isSaving = true);
    final success = await ref.read(settingsProvider.notifier).saveSettings(_pendingSettings!);
    setState(() => _isSaving = false);

    if (success && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('STATION CONFIGURATION COMMITTED AND IMMUTABLY SEALED'), backgroundColor: ForensicTheme.success)
      );
      _currentPinController.clear();
      _newPinController.clear();
      _confirmPinController.clear();
    }
  }
}
