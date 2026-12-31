// ── Telemetry (from /system/stats) ──────────────────────
class TelemetryData {
  final String health;
  final int protectedDrives;
  final int activeScans;
  final double cpuUtilization;
  final double memUtilization;
  final bool isAdmin;
  final bool isLocked;
  final List<Map<String, dynamic>> recentActivity;

  TelemetryData({
    required this.health,
    required this.protectedDrives,
    required this.activeScans,
    required this.cpuUtilization,
    required this.memUtilization,
    required this.isAdmin,
    required this.isLocked,
    required this.recentActivity,
  });

  factory TelemetryData.fromBackend(Map<String, dynamic> json) {
    // Handle health as either "nominal"/"locked" or "85%" format
    final rawHealth = json['health'] ?? 'Unknown';
    final isLocked = rawHealth == 'locked';

    // Parse protected_drives (could be int or string)
    int drives = 0;
    final rawDrives = json['protected_drives'];
    if (rawDrives is int) {
      drives = rawDrives;
    } else if (rawDrives is String) {
      drives = int.tryParse(rawDrives) ?? 0;
    }

    // Parse active_scans
    int scans = 0;
    final rawScans = json['active_scans'];
    if (rawScans is int) {
      scans = rawScans;
    } else if (rawScans is String) {
      scans = int.tryParse(rawScans) ?? 0;
    }

    return TelemetryData(
      health: rawHealth.toString(),
      protectedDrives: drives,
      activeScans: scans,
      cpuUtilization: (json['cpu_utilization'] ?? 0.0).toDouble(),
      memUtilization: (json['mem_utilization'] ?? 0.0).toDouble(),
      isAdmin: json['is_admin'] ?? false,
      isLocked: isLocked,
      recentActivity: List<Map<String, dynamic>>.from(
        (json['recent_activity'] ?? []).map((e) => Map<String, dynamic>.from(e)),
      ),
    );
  }

  static TelemetryData empty() => TelemetryData(
    health: 'OFFLINE',
    protectedDrives: 0,
    activeScans: 0,
    cpuUtilization: 0,
    memUtilization: 0,
    isAdmin: false,
    isLocked: false,
    recentActivity: [],
  );
}

// ── Device (from /devices) ──────────────────────────────
class DeviceInfo {
  final String deviceId;
  final String path;
  final int sizeBytes;
  final String model;
  final String serial;
  final String interface_;
  final String mediaType;
  final bool isRemovable;
  final bool isAdminAccessible;
  final String status;
  final String? note;
  final String displayName;
  final double sizeGb;
  final List<Map<String, dynamic>> partitions;

  DeviceInfo({
    required this.deviceId,
    required this.path,
    required this.sizeBytes,
    required this.model,
    required this.serial,
    required this.interface_,
    this.mediaType = 'HDD',
    this.isRemovable = false,
    this.isAdminAccessible = true,
    this.status = 'OK',
    this.note,
    this.displayName = '',
    this.sizeGb = 0,
    this.partitions = const [],
  });

  factory DeviceInfo.fromJson(Map<String, dynamic> json) {
    return DeviceInfo(
      deviceId: json['id'] ?? json['device_id'] ?? '',
      path: json['path'] ?? '',
      sizeBytes: json['size_bytes'] ?? 0,
      model: json['model'] ?? 'Unknown',
      serial: json['serial'] ?? '',
      interface_: json['interface'] ?? '',
      mediaType: json['media_type'] ?? 'HDD',
      isRemovable: json['is_removable'] ?? false,
      isAdminAccessible: json['is_admin_accessible'] ?? true,
      status: json['status'] ?? 'OK',
      note: json['note'],
      displayName: json['display_name'] ?? json['model'] ?? '',
      sizeGb: (json['size_gb'] ?? 0).toDouble(),
      partitions: (json['partitions'] as List<dynamic>? ?? []).map((p) => Map<String, dynamic>.from(p)).toList(),
    );
  }

  String get sizeHuman {
    if (sizeBytes == 0) return 'N/A';
    final gb = sizeBytes / (1024 * 1024 * 1024);
    if (gb >= 1000) return '${(gb / 1024).toStringAsFixed(1)} TB';
    return '${gb.toStringAsFixed(1)} GB';
  }

  /// Category for grouped dropdown
  String get category {
    switch (mediaType) {
      case 'NVME_SSD':
      case 'SATA_SSD':
      case 'HDD':
      case 'FIXED':
        return 'INTERNAL';
      case 'USB_FLASH':
      case 'USB_HDD':
      case 'SD_CARD':
      case 'REMOVABLE':
        return 'REMOVABLE';
      case 'OPTICAL':
        return 'OPTICAL';
      case 'MTP_PHONE':
        return 'PHONES';
      case 'DISK_IMAGE':
        return 'IMAGES';
      default:
        return 'OTHER';
    }
  }
}

// ── Scan Job (from /job/{id}) ───────────────────────────
class ForensicJob {
  final String jobId;
  final String sessionId;
  final String state;
  final double progress;
  final int artifactsFound;
  final int scannedSectors;
  final List<String> errors;
  final String? phase;
  final String? phaseLabel;

  ForensicJob({
    required this.jobId,
    required this.sessionId,
    required this.state,
    required this.progress,
    required this.artifactsFound,
    required this.scannedSectors,
    required this.errors,
    this.phase,
    this.phaseLabel,
  });

  factory ForensicJob.fromJson(Map<String, dynamic> json) {
    return ForensicJob(
      jobId: json['job_id'] ?? '',
      sessionId: json['session_id'] ?? '',
      state: json['state'] ?? 'unknown',
      progress: (json['progress'] ?? 0.0).toDouble(),
      artifactsFound: json['artifacts_found'] ?? 0,
      scannedSectors: json['scanned_sectors'] ?? 0,
      errors: List<String>.from(json['errors'] ?? []),
      phase: json['phase'],
      phaseLabel: json['phase_label'],
    );
  }

  bool get isRunning => state == 'processing' || state == 'queued' || state == 'running';
  bool get isCompleted => state == 'completed';
  bool get isFailed => state == 'failed';
}

// ── Session Manifest (from /session/{id}/manifest) ──────
class SessionManifest {
  final String sessionId;
  final String source;
  final String? startedAt;
  final String? endedAt;
  final String mode;
  final List<ForensicArtifact> artifacts;
  final int totalItems;
  final int currentPage;

  SessionManifest({
    required this.sessionId,
    required this.source,
    this.startedAt,
    this.endedAt,
    required this.mode,
    required this.artifacts,
    required this.totalItems,
    required this.currentPage,
  });

  factory SessionManifest.fromJson(Map<String, dynamic> json) {
    final pagination = json['pagination'] ?? {};
    return SessionManifest(
      sessionId: json['session_id'] ?? '',
      source: json['source'] ?? '',
      startedAt: json['started_at'],
      endedAt: json['ended_at'],
      mode: json['mode'] ?? 'quick',
      artifacts: (json['artifacts'] as List? ?? [])
          .map((a) => ForensicArtifact.fromJson(a, sessionId: json['session_id'] ?? ''))
          .toList(),
      totalItems: pagination['total_items'] ?? 0,
      currentPage: pagination['page'] ?? 1,
    );
  }
}

// ── Artifact (from session manifest) ────────────────────
class ForensicArtifact {
  final String sessionId;
  final String jobId;
  final String artifactId;
  final String fileName;
  final String fileType;
  final int sizeBytes;
  final int offsetBytes;
  final int lba;
  final String sha256;
  final String carvedAt;
  final int recoveryScore;
  final double mlConfidence;
  final String? originalFilename;
  final String recoveryMethod;
  final String? createdAtMft;
  final String? modifiedAtMft;
  final String? accessedAtMft;
  final bool isVerified;
  final String? path;

  ForensicArtifact({
    required this.sessionId,
    required this.jobId,
    required this.artifactId,
    required this.fileName,
    required this.fileType,
    required this.sizeBytes,
    required this.offsetBytes,
    required this.lba,
    required this.sha256,
    required this.carvedAt,
    required this.recoveryScore,
    required this.mlConfidence,
    this.originalFilename,
    this.recoveryMethod = "SIGNATURE_CARVING",
    this.createdAtMft,
    this.modifiedAtMft,
    this.accessedAtMft,
    this.isVerified = false,
    this.path,
  });

  factory ForensicArtifact.fromJson(Map<String, dynamic> json, {String sessionId = ''}) {
    return ForensicArtifact(
      sessionId: json['session_id'] ?? sessionId,
      jobId: json['job_id'] ?? '',
      artifactId: json['artifact_id'] ?? '',
      fileName: json['file_name'] ?? '',
      fileType: json['file_type'] ?? 'unknown',
      sizeBytes: json['size_bytes'] ?? 0,
      offsetBytes: json['offset_bytes'] ?? 0,
      lba: json['lba'] ?? 0,
      sha256: json['sha256'] ?? '',
      carvedAt: json['carved_at'] ?? '',
      recoveryScore: json['recovery_score'] ?? 100,
      mlConfidence: (json['ml_confidence'] ?? 1.0).toDouble(),
      originalFilename: json['original_filename'],
      recoveryMethod: json['recovery_method'] ?? 'SIGNATURE_CARVING',
      createdAtMft: json['created_at_mft'],
      modifiedAtMft: json['modified_at_mft'],
      accessedAtMft: json['accessed_at_mft'],
      isVerified: (json['is_verified'] == 1) || (json['is_verified'] == true),
      path: json['path'],
    );
  }

  String get sizeHuman {
    if (sizeBytes < 1024) return '$sizeBytes B';
    if (sizeBytes < 1024 * 1024) return '${(sizeBytes / 1024).toStringAsFixed(1)} KB';
    return '${(sizeBytes / (1024 * 1024)).toStringAsFixed(1)} MB';
  }

  String get typeLabel => fileType.toUpperCase();
}

// ── Sector Map (from /api/device/{id}/sector_map) ───────
class SectorMapData {
  final String deviceId;
  final List<SectorEntry> sectors;
  final String totalMapped;
  final double healthScore;

  SectorMapData({
    required this.deviceId,
    required this.sectors,
    required this.totalMapped,
    required this.healthScore,
  });

  factory SectorMapData.fromJson(Map<String, dynamic> json) {
    return SectorMapData(
      deviceId: json['device_id'] ?? '',
      sectors: (json['sectors'] as List? ?? [])
          .map((s) => SectorEntry.fromJson(s))
          .toList(),
      totalMapped: json['total_mapped'] ?? '0',
      healthScore: (json['health_score'] ?? 0.0).toDouble(),
    );
  }
}

class SectorEntry {
  final int id;
  final String status;

  SectorEntry({required this.id, required this.status});

  factory SectorEntry.fromJson(Map<String, dynamic> json) {
    return SectorEntry(
      id: json['id'] ?? 0,
      status: json['status'] ?? 'empty',
    );
  }
}
// ── Partition Map (from /device/{id}/partition_map) ─────
class PartitionMap {
  final String type;
  final List<PartitionEntry> partitions;
  final String? error;

  PartitionMap({
    required this.type,
    required this.partitions,
    this.error,
  });

  factory PartitionMap.fromJson(Map<String, dynamic> json) {
    return PartitionMap(
      type: json['type'] ?? 'Unknown',
      partitions: (json['partitions'] as List? ?? [])
          .map((p) => PartitionEntry.fromJson(p))
          .toList(),
      error: json['error'],
    );
  }
}

class PartitionEntry {
  final int index;
  final String type;
  final int startSector;
  final int sizeSectors;
  final String sizeHuman;

  PartitionEntry({
    required this.index,
    required this.type,
    required this.startSector,
    required this.sizeSectors,
    required this.sizeHuman,
  });

  factory PartitionEntry.fromJson(Map<String, dynamic> json) {
    return PartitionEntry(
      index: json['index'] ?? 0,
      type: json['type'] ?? 'Unknown',
      startSector: json['start_sector'] ?? 0,
      sizeSectors: json['size_sectors'] ?? 0,
      sizeHuman: json['size_human'] ?? '0 B',
    );
  }
}
class SystemHealth {
  final double cpuPercent;
  final double memoryPercent;
  final double diskIoMbs;
  final int protectedDrives;
  final String nodeStatus;
  final double ssdNvmePercent;
  final bool aiTpuActive;
  final double memoryUsedGb;
  final double memoryTotalGb;
  final double diskUsedGb;
  final String? timestamp;

  SystemHealth({
    required this.cpuPercent,
    required this.memoryPercent,
    required this.diskIoMbs,
    required this.protectedDrives,
    required this.nodeStatus,
    required this.ssdNvmePercent,
    required this.aiTpuActive,
    required this.memoryUsedGb,
    required this.memoryTotalGb,
    required this.diskUsedGb,
    this.timestamp,
  });

  factory SystemHealth.fromJson(Map<String, dynamic> json) {
    return SystemHealth(
      cpuPercent: (json['cpu_percent'] ?? 0.0).toDouble(),
      memoryPercent: (json['memory_percent'] ?? 0.0).toDouble(),
      memoryUsedGb: (json['memory_used_gb'] ?? 0.0).toDouble(),
      memoryTotalGb: (json['memory_total_gb'] ?? 0.0).toDouble(),
      diskIoMbs: (json['disk_io_mbs'] ?? 0.0).toDouble(),
      protectedDrives: json['protected_drives'] ?? 0,
      nodeStatus: json['node_status'] ?? 'nominal',
      ssdNvmePercent: (json['disk_percent'] ?? 0.0).toDouble(),
      diskUsedGb: (json['disk_used_gb'] ?? 0.0).toDouble(),
      aiTpuActive: json['ai_tpu_active'] ?? false,
      timestamp: json['timestamp'],
    );
  }

  factory SystemHealth.empty() {
    return SystemHealth(
      cpuPercent: 0.0,
      memoryPercent: 0.0,
      memoryUsedGb: 0.0,
      memoryTotalGb: 0.0,
      diskIoMbs: 0.0,
      protectedDrives: 0,
      nodeStatus: 'nominal',
      ssdNvmePercent: 0.0,
      diskUsedGb: 0.0,
      aiTpuActive: false,
    );
  }
}
class AuditLogEntry {
  final String timestamp;
  final String actor;
  final String action;
  final String? sessionId;
  final Map<String, dynamic> details;
  final String signature;
  final bool verified;

  AuditLogEntry({
    required this.timestamp,
    required this.actor,
    required this.action,
    this.sessionId,
    required this.details,
    required this.signature,
    required this.verified,
  });

  factory AuditLogEntry.fromJson(Map<String, dynamic> json) {
    final data = json['data'] ?? {};
    return AuditLogEntry(
      timestamp: data['timestamp'] ?? '',
      actor: data['actor'] ?? 'unknown',
      action: data['action'] ?? 'unknown',
      sessionId: data['session_id'],
      details: Map<String, dynamic>.from(data['details'] ?? {}),
      signature: json['signature'] ?? '',
      verified: json['verified'] ?? false,
    );
  }
}

class ArtifactCluster {
  final String id;
  final String name;
  final int count;
  final double relevance;
  final String color;

  ArtifactCluster({
    required this.id,
    required this.name,
    required this.count,
    required this.relevance,
    required this.color,
  });

  factory ArtifactCluster.fromJson(Map<String, dynamic> json) {
    return ArtifactCluster(
      id: json['id'] ?? '',
      name: json['name'] ?? '',
      count: json['count'] ?? 0,
      relevance: (json['relevance'] ?? 0.0).toDouble(),
      color: json['color'] ?? '#FFFFFF',
    );
  }
}

class ForensicCase {
  final String id;
  final String name;
  final String description;
  final String investigator;
  final String createdAt;
  final String updatedAt;
  final String status;
  final String priority;
  final String? tag;
  final int totalArtifacts;
  final int totalScans;
  final String? notes;

  ForensicCase({
    required this.id,
    required this.name,
    required this.description,
    required this.investigator,
    required this.createdAt,
    required this.updatedAt,
    required this.status,
    required this.priority,
    this.tag,
    required this.totalArtifacts,
    required this.totalScans,
    this.notes,
  });

  factory ForensicCase.fromJson(Map<String, dynamic> json) {
    return ForensicCase(
      id: json['id'] ?? '',
      name: json['name'] ?? 'Unnamed Case',
      description: json['description'] ?? '',
      investigator: json['investigator'] ?? 'unknown',
      createdAt: json['created_at'] ?? '',
      updatedAt: json['updated_at'] ?? '',
      status: json['status'] ?? 'OPEN',
      priority: json['priority'] ?? 'NORMAL',
      tag: json['tag'],
      totalArtifacts: json['total_artifacts'] ?? 0,
      totalScans: json['total_scans'] ?? 0,
      notes: json['notes'],
    );
  }
}

class CaseSummary {
  final int totalScans;
  final int totalArtifacts;
  final int devicesScanned;
  final double totalSizeMb;
  final Map<String, int> artifactTypes;
  final Map<String, int> recoveryMethods;

  CaseSummary({
    required this.totalScans,
    required this.totalArtifacts,
    required this.devicesScanned,
    required this.totalSizeMb,
    required this.artifactTypes,
    required this.recoveryMethods,
  });

  factory CaseSummary.fromJson(Map<String, dynamic> json) {
    return CaseSummary(
      totalScans: json['total_scans'] ?? 0,
      totalArtifacts: json['total_artifacts'] ?? 0,
      devicesScanned: json['devices_scanned'] ?? 0,
      totalSizeMb: (json['total_size_mb'] ?? 0.0).toDouble(),
      artifactTypes: Map<String, int>.from(json['artifact_types'] ?? {}),
      recoveryMethods: Map<String, int>.from(json['recovery_methods'] ?? {}),
    );
  }
}

class ForensicSettings {
  final int backendPort;
  final String backendHost;
  final int scanChunkKb;
  final int maxConcurrentJobs;
  final String lockdownPin;
  final String artifactsDir;
  final String reportsDir;
  final String restoredDir;
  final int wsIntervalMs;
  final bool enableMftScan;
  final bool enableFatScan;
  final bool enableEntropyAnalysis;
  final double entropyThreshold;
  final int maxArtifactSizeMb;
  final int quickScanPct;
  final String theme;
  final String investigatorName;
  final String nodeLabel;
  final bool enforceWriteBlock;
  final String defaultHashAlgorithm;
  final bool autoVerifyOnIngestion;
  final int sessionTimeoutMinutes;
  final String wipingStandard;
  final bool airGappedMode;
  final double mlConfidenceThreshold;
  final String complianceStandard;

  ForensicSettings({
    required this.backendPort,
    required this.backendHost,
    required this.scanChunkKb,
    required this.maxConcurrentJobs,
    required this.lockdownPin,
    required this.artifactsDir,
    required this.reportsDir,
    required this.restoredDir,
    required this.wsIntervalMs,
    required this.enableMftScan,
    required this.enableFatScan,
    required this.enableEntropyAnalysis,
    required this.entropyThreshold,
    required this.maxArtifactSizeMb,
    required this.quickScanPct,
    required this.theme,
    required this.investigatorName,
    required this.nodeLabel,
    required this.enforceWriteBlock,
    required this.defaultHashAlgorithm,
    required this.autoVerifyOnIngestion,
    required this.sessionTimeoutMinutes,
    required this.wipingStandard,
    required this.airGappedMode,
    required this.mlConfidenceThreshold,
    required this.complianceStandard,
  });

  factory ForensicSettings.fromJson(Map<String, dynamic> json) {
    return ForensicSettings(
      backendPort: json['backend_port'] ?? 8002,
      backendHost: json['backend_host'] ?? '127.0.0.1',
      scanChunkKb: json['scan_chunk_kb'] ?? 64,
      maxConcurrentJobs: json['max_concurrent_jobs'] ?? 2,
      lockdownPin: json['lockdown_pin'] ?? '0000',
      artifactsDir: json['artifacts_dir'] ?? './artifacts',
      reportsDir: json['reports_dir'] ?? './reports',
      restoredDir: json['restored_dir'] ?? './restored',
      wsIntervalMs: json['ws_interval_ms'] ?? 300,
      enableMftScan: json['enable_mft_scan'] ?? true,
      enableFatScan: json['enable_fat_scan'] ?? true,
      enableEntropyAnalysis: json['enable_entropy_analysis'] ?? true,
      entropyThreshold: (json['entropy_threshold'] ?? 7.8).toDouble(),
      maxArtifactSizeMb: json['max_artifact_size_mb'] ?? 500,
      quickScanPct: json['quick_scan_pct'] ?? 10,
      theme: json['theme'] ?? 'FORENSIC_DARK',
      investigatorName: json['investigator_name'] ?? '',
      nodeLabel: json['node_label'] ?? '',
      enforceWriteBlock: json['enforce_write_block'] ?? true,
      defaultHashAlgorithm: json['default_hash_algorithm'] ?? 'SHA-256',
      autoVerifyOnIngestion: json['auto_verify_on_ingestion'] ?? true,
      sessionTimeoutMinutes: json['session_timeout_minutes'] ?? 30,
      wipingStandard: json['wiping_standard'] ?? 'DoD_3Pass',
      airGappedMode: json['air_gapped_mode'] ?? false,
      mlConfidenceThreshold: (json['ml_confidence_threshold'] ?? 0.85).toDouble(),
      complianceStandard: json['compliance_standard'] ?? 'ISO_27037',
    );
  }

  Map<String, dynamic> toJson() => {
    'backend_port': backendPort,
    'backend_host': backendHost,
    'scan_chunk_kb': scanChunkKb,
    'max_concurrent_jobs': maxConcurrentJobs,
    'lockdown_pin': lockdownPin,
    'artifacts_dir': artifactsDir,
    'reports_dir': reportsDir,
    'restored_dir': restoredDir,
    'ws_interval_ms': wsIntervalMs,
    'enable_mft_scan': enableMftScan,
    'enable_fat_scan': enableFatScan,
    'enable_entropy_analysis': enableEntropyAnalysis,
    'entropy_threshold': entropyThreshold,
    'max_artifact_size_mb': maxArtifactSizeMb,
    'quick_scan_pct': quickScanPct,
    'theme': theme,
    'investigator_name': investigatorName,
    'node_label': nodeLabel,
    'enforce_write_block': enforceWriteBlock,
    'default_hash_algorithm': defaultHashAlgorithm,
    'auto_verify_on_ingestion': autoVerifyOnIngestion,
    'session_timeout_minutes': sessionTimeoutMinutes,
    'wiping_standard': wipingStandard,
    'air_gapped_mode': airGappedMode,
    'ml_confidence_threshold': mlConfidenceThreshold,
    'compliance_standard': complianceStandard,
  };

  ForensicSettings copyWith({
    int? backendPort,
    String? backendHost,
    int? scanChunkKb,
    int? maxConcurrentJobs,
    String? lockdownPin,
    String? artifactsDir,
    String? reportsDir,
    String? restoredDir,
    int? wsIntervalMs,
    bool? enableMftScan,
    bool? enableFatScan,
    bool? enableEntropyAnalysis,
    double? entropyThreshold,
    int? maxArtifactSizeMb,
    int? quickScanPct,
    String? theme,
    String? investigatorName,
    String? nodeLabel,
    bool? enforceWriteBlock,
    String? defaultHashAlgorithm,
    bool? autoVerifyOnIngestion,
    int? sessionTimeoutMinutes,
    String? wipingStandard,
    bool? airGappedMode,
    double? mlConfidenceThreshold,
    String? complianceStandard,
  }) {
    return ForensicSettings(
      backendPort: backendPort ?? this.backendPort,
      backendHost: backendHost ?? this.backendHost,
      scanChunkKb: scanChunkKb ?? this.scanChunkKb,
      maxConcurrentJobs: maxConcurrentJobs ?? this.maxConcurrentJobs,
      lockdownPin: lockdownPin ?? this.lockdownPin,
      artifactsDir: artifactsDir ?? this.artifactsDir,
      reportsDir: reportsDir ?? this.reportsDir,
      restoredDir: restoredDir ?? this.restoredDir,
      wsIntervalMs: wsIntervalMs ?? this.wsIntervalMs,
      enableMftScan: enableMftScan ?? this.enableMftScan,
      enableFatScan: enableFatScan ?? this.enableFatScan,
      enableEntropyAnalysis: enableEntropyAnalysis ?? this.enableEntropyAnalysis,
      entropyThreshold: entropyThreshold ?? this.entropyThreshold,
      maxArtifactSizeMb: maxArtifactSizeMb ?? this.maxArtifactSizeMb,
      quickScanPct: quickScanPct ?? this.quickScanPct,
      theme: theme ?? this.theme,
      investigatorName: investigatorName ?? this.investigatorName,
      nodeLabel: nodeLabel ?? this.nodeLabel,
      enforceWriteBlock: enforceWriteBlock ?? this.enforceWriteBlock,
      defaultHashAlgorithm: defaultHashAlgorithm ?? this.defaultHashAlgorithm,
      autoVerifyOnIngestion: autoVerifyOnIngestion ?? this.autoVerifyOnIngestion,
      sessionTimeoutMinutes: sessionTimeoutMinutes ?? this.sessionTimeoutMinutes,
      wipingStandard: wipingStandard ?? this.wipingStandard,
      airGappedMode: airGappedMode ?? this.airGappedMode,
      mlConfidenceThreshold: mlConfidenceThreshold ?? this.mlConfidenceThreshold,
      complianceStandard: complianceStandard ?? this.complianceStandard,
    );
  }
}
