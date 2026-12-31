library;

/// Data models for AegisRecover Simple Mode recovery intents.
/// Mirrors backend DTOs defined in src/service/simple_recovery_api.py.

enum LocationType {
  drive,
  recycleBin,
  desktop,
  customFolder,
  diskImage,
}

enum HealthVerdict {
  ok,
  warning,
  blocked,
}

enum RecoverabilityState {
  intact,
  partial,
  metadataOnly,
  likelyErased,
}

class LocationItem {
  final String id;
  final LocationType type;
  final String displayName;
  final String subtitle;
  final int sizeBytes;
  final int freeBytes;
  final int usedBytes;
  final String? driveType;
  final bool trimEnabled;
  final bool isRemovable;
  final bool isSystem;
  final bool isSsd;
  final String? filesystem;
  final HealthVerdict healthVerdict;
  final String? expertDevicePath;

  const LocationItem({
    required this.id,
    required this.type,
    required this.displayName,
    required this.subtitle,
    required this.sizeBytes,
    required this.freeBytes,
    this.usedBytes = 0,
    this.driveType,
    this.trimEnabled = false,
    this.isRemovable = false,
    this.isSystem = false,
    this.isSsd = false,
    this.filesystem,
    this.healthVerdict = HealthVerdict.ok,
    this.expertDevicePath,
  });

  double get usedRatio {
    if (sizeBytes <= 0) return 0.0;
    final used = usedBytes > 0 ? usedBytes : (sizeBytes - freeBytes);
    return (used / sizeBytes).clamp(0.0, 1.0);
  }

  String? get driveTypeChip {
    if (driveType != null && driveType!.isNotEmpty) {
      return switch (driveType!.toLowerCase()) {
        'ssd' => 'SSD',
        'hdd' => 'HDD',
        'removable' => 'Removable',
        _ => driveType,
      };
    }
    if (isRemovable) return 'Removable';
    if (isSsd) return 'SSD';
    if (type == LocationType.drive) return 'HDD';
    return null;
  }

  bool get isLowSpace => sizeBytes > 0 && usedRatio > 0.95;

  factory LocationItem.fromJson(Map<String, dynamic> json) {
    LocationType parseType(String? t) {
      switch (t) {
        case 'recycle_bin':
          return LocationType.recycleBin;
        case 'desktop':
          return LocationType.desktop;
        case 'custom_folder':
          return LocationType.customFolder;
        case 'disk_image':
          return LocationType.diskImage;
        default:
          return LocationType.drive;
      }
    }

    HealthVerdict parseHealth(String? h) {
      switch (h) {
        case 'warning':
          return HealthVerdict.warning;
        case 'blocked':
          return HealthVerdict.blocked;
        default:
          return HealthVerdict.ok;
      }
    }

    return LocationItem(
      id: json['id'] as String,
      type: parseType(json['type'] as String?),
      displayName: json['display_name'] as String,
      subtitle: json['subtitle'] as String,
      sizeBytes: json['size_bytes'] as int? ?? 0,
      freeBytes: json['free_bytes'] as int? ?? 0,
      usedBytes: json['used_bytes'] as int? ?? 0,
      driveType: json['drive_type'] as String?,
      trimEnabled: json['trim_enabled'] as bool? ?? (json['is_ssd'] as bool? ?? false),
      isRemovable: json['is_removable'] as bool? ?? false,
      isSystem: json['is_system'] as bool? ?? false,
      isSsd: json['is_ssd'] as bool? ?? false,
      filesystem: json['filesystem'] as String?,
      healthVerdict: parseHealth(json['health_verdict'] as String?),
      expertDevicePath: json['expert_device_path'] as String?,
    );
  }
}

class RecoveryStatus {
  final String recoveryId;
  final String locationId;
  final String stage;
  final double percent;
  final int bytesScanned;
  final int totalBytes;
  final int? etaSeconds;
  final String etaFormatted;
  final int filesFound;
  final Map<String, int> categoryCounts;
  final List<String> errors;

  const RecoveryStatus({
    required this.recoveryId,
    required this.locationId,
    required this.stage,
    required this.percent,
    required this.bytesScanned,
    required this.totalBytes,
    this.etaSeconds,
    required this.etaFormatted,
    required this.filesFound,
    required this.categoryCounts,
    this.errors = const [],
  });

  factory RecoveryStatus.fromJson(Map<String, dynamic> json) {
    final rawCats = json['category_counts'] as Map<String, dynamic>? ?? {};
    final Map<String, int> cats = {};
    rawCats.forEach((k, v) {
      cats[k] = (v as num).toInt();
    });

    return RecoveryStatus(
      recoveryId: json['recovery_id'] as String,
      locationId: json['location_id'] as String,
      stage: json['stage'] as String,
      percent: (json['percent'] as num).toDouble(),
      bytesScanned: json['bytes_scanned'] as int? ?? 0,
      totalBytes: json['total_bytes'] as int? ?? 0,
      etaSeconds: json['eta_seconds'] as int?,
      etaFormatted: json['eta_formatted'] as String? ?? 'Calculating...',
      filesFound: json['files_found'] as int? ?? 0,
      categoryCounts: cats,
      errors: (json['errors'] as List<dynamic>?)?.map((e) => e.toString()).toList() ?? const [],
    );
  }
}

class RecoveredFileItem {
  final String id;
  final String displayName;
  final String category;
  final int sizeBytes;
  final String? modifiedDate;
  final String? createdDate;
  final String? originalPath;
  final RecoverabilityState recoverability;
  final double overwrittenPercent;
  final String reason;
  final bool repaired;
  final bool experimental;
  final double validationScore;
  final bool isTruncated;
  final bool? opensCorrectly;
  final bool isDuplicate;
  final bool isFragment;
  final bool isExisting;
  final bool isMatchedExisting;
  final String sourceKind;
  final Map<String, dynamic> expertDetails;

  const RecoveredFileItem({
    required this.id,
    required this.displayName,
    required this.category,
    required this.sizeBytes,
    this.modifiedDate,
    this.createdDate,
    this.originalPath,
    required this.recoverability,
    this.overwrittenPercent = 0.0,
    required this.reason,
    this.repaired = false,
    this.experimental = false,
    this.validationScore = 1.0,
    this.isTruncated = false,
    this.opensCorrectly,
    this.isDuplicate = false,
    this.isFragment = false,
    this.isExisting = false,
    this.isMatchedExisting = false,
    this.sourceKind = 'deleted',
    this.expertDetails = const {},
  });

  factory RecoveredFileItem.fromJson(Map<String, dynamic> json) {
    RecoverabilityState parseState(String? s) {
      switch (s) {
        case 'PARTIAL':
          return RecoverabilityState.partial;
        case 'METADATA_ONLY':
          return RecoverabilityState.metadataOnly;
        case 'LIKELY_ERASED':
          return RecoverabilityState.likelyErased;
        default:
          return RecoverabilityState.intact;
      }
    }

    return RecoveredFileItem(
      id: json['id'] as String,
      displayName: json['display_name'] as String,
      category: json['category'] as String,
      sizeBytes: json['size_bytes'] as int? ?? 0,
      modifiedDate: json['modified_date'] as String?,
      createdDate: json['created_date'] as String?,
      originalPath: json['original_path'] as String?,
      recoverability: parseState(json['recoverability'] as String?),
      overwrittenPercent: (json['overwritten_percent'] as num?)?.toDouble() ?? 0.0,
      reason: json['reason'] as String? ?? '',
      repaired: json['repaired'] as bool? ?? false,
      experimental: json['experimental'] as bool? ?? false,
      validationScore: (json['validation_score'] as num?)?.toDouble() ?? 1.0,
      isTruncated: json['is_truncated'] as bool? ?? false,
      opensCorrectly: json['opens_correctly'] as bool?,
      isDuplicate: json['is_duplicate'] as bool? ?? false,
      isFragment: json['is_fragment'] as bool? ?? false,
      isExisting: json['is_existing'] as bool? ?? false,
      isMatchedExisting: json['is_matched_existing'] as bool? ?? false,
      sourceKind: json['source_kind'] as String? ?? 'deleted',
      expertDetails: json['expert_details'] as Map<String, dynamic>? ?? const {},
    );
  }
}

class RecoveryItemsMeta {
  final int totalCount;
  final int matchedExistingCount;
  final int deletedTotalCount;
  final int fsDeletedCount;
  final int carvedCount;
  final int existingTotalCount;
  final int recycleInBinCount;
  final int recycleEmptiedCount;
  final Map<String, int> categoryCounts;

  const RecoveryItemsMeta({
    this.totalCount = 0,
    this.matchedExistingCount = 0,
    this.deletedTotalCount = 0,
    this.fsDeletedCount = 0,
    this.carvedCount = 0,
    this.existingTotalCount = 0,
    this.recycleInBinCount = 0,
    this.recycleEmptiedCount = 0,
    this.categoryCounts = const {},
  });

  factory RecoveryItemsMeta.fromJson(Map<String, dynamic> json) {
    final rawCounts = json['category_counts'];
    final parsedCounts = <String, int>{};
    if (rawCounts is Map) {
      rawCounts.forEach((k, v) {
        if (k is String && v is num) {
          parsedCounts[k] = v.toInt();
        }
      });
    }
    return RecoveryItemsMeta(
      totalCount: json['total_count'] as int? ?? 0,
      matchedExistingCount: json['matched_existing_count'] as int? ?? 0,
      deletedTotalCount: json['deleted_total_count'] as int? ?? 0,
      fsDeletedCount: json['fs_deleted_count'] as int? ?? 0,
      carvedCount: json['carved_count'] as int? ?? 0,
      existingTotalCount: json['existing_total_count'] as int? ?? 0,
      recycleInBinCount: json['recycle_in_bin_count'] as int? ?? 0,
      recycleEmptiedCount: json['recycle_emptied_count'] as int? ?? 0,
      categoryCounts: parsedCounts,
    );
  }
}

class DestinationValidation {
  final bool valid;
  final String reason;
  final bool isSafeDifferentDrive;
  final int freeBytes;
  final bool isSystemDrive;
  final bool isLowSpace;

  const DestinationValidation({
    required this.valid,
    required this.reason,
    required this.isSafeDifferentDrive,
    required this.freeBytes,
    this.isSystemDrive = false,
    this.isLowSpace = false,
  });

  factory DestinationValidation.fromJson(Map<String, dynamic> json) {
    return DestinationValidation(
      valid: json['valid'] as bool? ?? false,
      reason: json['reason'] as String? ?? '',
      isSafeDifferentDrive: json['is_safe_different_drive'] as bool? ?? false,
      freeBytes: json['free_bytes'] as int? ?? 0,
      isSystemDrive: json['is_system_drive'] as bool? ?? false,
      isLowSpace: json['is_low_space'] as bool? ?? false,
    );
  }
}

/// Returns `true` when [destPath] resides on a drive flagged with low space.
bool isDestinationDriveLowSpace(
  String destPath,
  DestinationValidation? destValid,
  List<LocationItem>? locations,
) {
  if (destValid?.isLowSpace == true) return true;
  if (locations == null || destPath.trim().isEmpty) return false;
  final normDest = destPath.trim().toUpperCase();
  if (normDest.length < 2 || normDest[1] != ':') return false;
  final destDrive = normDest.substring(0, 2);
  for (final loc in locations) {
    if (loc.type != LocationType.drive || !loc.isLowSpace) continue;
    final idMatch = RegExp(r'^drive_([a-z])$').firstMatch(loc.id.toLowerCase());
    final String? locDrive = idMatch != null
        ? '${idMatch.group(1)!.toUpperCase()}:'
        : (loc.expertDevicePath?.toUpperCase().contains(destDrive) == true
            ? destDrive
            : null);
    if (locDrive == destDrive) return true;
  }
  return false;
}
