import 'dart:async';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:dio/dio.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../models/aegis_failure.dart';
import '../../models/simple_recovery_models.dart';
import '../../providers/simple_recovery_providers.dart';
import '../../services/thumbnail_cache.dart';

/// Screen 2 of Simple Mode (v3): Unified "Scan & review".
///
/// Merges live scan progress with incremental, filterable, previewable results
/// and allows recovery while the scan is still running.
class ScanningView extends ConsumerStatefulWidget {
  const ScanningView({super.key});

  @override
  ConsumerState<ScanningView> createState() => _ScanningViewState();
}

class _ScanningViewState extends ConsumerState<ScanningView> {
  Timer? _pollTimer;
  bool _isPaused = false;
  bool _isRestoring = false;
  bool _isElevating = false;
  bool _elevationSucceeded = false;
  String? _errorMessage;
  String? _errorDetails;
  final TextEditingController _searchCtrl = TextEditingController();
  final ThumbnailCache _thumbCache = ThumbnailCache.instance;

  @override
  void initState() {
    super.initState();
    _searchCtrl.text = ref.read(scanSearchQueryProvider);
    _pollOnce();
    _startPolling();
  }

  void _startPolling() {
    _pollTimer?.cancel();
    _pollTimer = Timer.periodic(const Duration(milliseconds: 900), (_) {
      if (!_isPaused) _pollOnce();
    });
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    _searchCtrl.dispose();
    super.dispose();
  }

  String _defaultDestinationFor(LocationItem? loc) {
    if (loc != null && loc.id == 'drive_d') {
      return r'C:\Recovered';
    }
    return r'D:\Recovered';
  }

  Future<void> _pollOnce() async {
    final recId = ref.read(activeRecoveryIdProvider);
    if (recId == null || !mounted) return;

    try {
      final api = ref.read(apiServiceProvider);
      final statusResp = await api.client.get('/api/recoveries/$recId');
      final status = RecoveryStatus.fromJson(
        statusResp.data as Map<String, dynamic>,
      );

      final onlyLikely = ref.read(onlyLikelyRecoverableProvider);
      final hideDupes = ref.read(hideDuplicatesFragmentsProvider);
      final includeExisting = ref.read(includeExistingProvider);
      final activeCat = ref.read(scanFilterCategoryProvider);
      final searchQuery = ref.read(scanSearchQueryProvider).trim();

      final itemsResp = await api.client.get(
        '/api/recoveries/$recId/items',
        queryParameters: {
          'only_likely_recoverable': onlyLikely,
          'hide_duplicates_fragments': hideDupes,
          'include_existing': includeExisting,
          if (activeCat != 'all') 'category': activeCat,
          if (searchQuery.isNotEmpty) 'q': searchQuery,
          'limit': 500,
        },
      );
      final dynamic itemsBody = itemsResp.data;
      final List<dynamic> rawItems = itemsBody is Map<String, dynamic>
          ? (itemsBody['items'] as List<dynamic>? ?? const [])
          : (itemsBody as List<dynamic>);
      final items = rawItems
          .map((e) => RecoveredFileItem.fromJson(e as Map<String, dynamic>))
          .toList();

      if (!mounted) return;
      ref.read(recoveryStatusProvider.notifier).state = status;
      ref.read(recoveryItemsProvider.notifier).state = items;
      if (itemsBody is Map<String, dynamic>) {
        ref.read(recoveryItemsMetaProvider.notifier).state =
            RecoveryItemsMeta.fromJson(itemsBody);
      }

      // Auto-select first item for preview if none selected yet.
      if (ref.read(previewItemProvider) == null && items.isNotEmpty) {
        ref.read(previewItemProvider.notifier).state = items.first;
      }

      // Validate default destination once.
      final loc = ref.read(selectedLocationProvider);
      final dest =
          ref.read(destinationPathProvider) ?? _defaultDestinationFor(loc);
      if (ref.read(destinationPathProvider) == null) {
        ref.read(destinationPathProvider.notifier).state = dest;
      }
      if (ref.read(destinationValidationProvider) == null) {
        _validateDestination(dest);
      }

      final String? scanErrorMsg = (status.stage == 'interrupted' ||
              status.stage == 'failed' ||
              status.errors.isNotEmpty)
          ? (status.errors.isNotEmpty
              ? status.errors.first
              : (status.stage == 'interrupted'
                  ? 'The source drive or folder was disconnected during scanning.'
                  : 'Could not scan this drive safely. Start Aegis Recover as Administrator and try again.'))
          : null;

      setState(() {
        _errorMessage = scanErrorMsg;
        _errorDetails = null;
      });

      if (status.stage == 'completed' ||
          status.stage == 'cancelled' ||
          status.stage == 'failed' ||
          status.stage == 'interrupted' ||
          status.percent >= 100.0) {
        _pollTimer?.cancel();
      }
    } catch (e) {
      if (!mounted) return;
      if (e is DioException && e.response?.statusCode == 404) {
        _pollTimer?.cancel();
      }
      final failure = AegisFailure.fromError(e);
      setState(() {
        _errorMessage = '${failure.message} ${failure.nextStep}';
        _errorDetails = failure.technicalDetail;
      });
    }
  }

  Future<void> _validateDestination(String path) async {
    final recId = ref.read(activeRecoveryIdProvider);
    if (recId == null) return;
    final allItems = ref.read(recoveryItemsProvider);
    final selectedIds = ref.read(selectedItemIdsProvider);
    final int selectedBytes = allItems
        .where((i) => selectedIds.contains(i.id))
        .fold(0, (acc, i) => acc + i.sizeBytes);
    try {
      final api = ref.read(apiServiceProvider);
      final resp = await api.client.post(
        '/api/recoveries/$recId/destination/validate',
        data: {
          'destination_path': path,
          'selected_bytes': selectedBytes,
        },
      );
      if (!mounted) return;
      ref.read(destinationValidationProvider.notifier).state =
          DestinationValidation.fromJson(resp.data as Map<String, dynamic>);
    } catch (_) {}
  }

  Future<void> _pickDestination() async {
    final path = await FilePicker.platform.getDirectoryPath(
      dialogTitle: 'Choose a folder to save recovered files',
    );
    if (path == null || path.isEmpty) return;
    ref.read(destinationPathProvider.notifier).state = path;
    await _validateDestination(path);
  }

  Future<void> _togglePause() async {
    final recId = ref.read(activeRecoveryIdProvider);
    if (recId == null) return;
    try {
      final api = ref.read(apiServiceProvider);
      if (_isPaused) {
        await api.client.post('/api/recoveries/$recId/resume');
      } else {
        await api.client.post('/api/recoveries/$recId/pause');
      }
      setState(() => _isPaused = !_isPaused);
    } catch (_) {}
  }

  Future<void> _stopScan() async {
    final recId = ref.read(activeRecoveryIdProvider);
    if (recId == null) return;
    try {
      final api = ref.read(apiServiceProvider);
      await api.client.post('/api/recoveries/$recId/cancel');
      _pollTimer?.cancel();
      await _pollOnce();
    } catch (_) {}
  }

  Future<void> _recoverSelected() async {
    final recId = ref.read(activeRecoveryIdProvider);
    final selectedIds = ref.read(selectedItemIdsProvider);
    final loc = ref.read(selectedLocationProvider);
    final dest =
        ref.read(destinationPathProvider) ?? _defaultDestinationFor(loc);
    if (recId == null || selectedIds.isEmpty) return;

    setState(() => _isRestoring = true);
    try {
      final api = ref.read(apiServiceProvider);
      final resp = await api.client.post(
        '/api/recoveries/$recId/restore',
        data: {
          'destination': dest,
          'item_ids': selectedIds.toList(),
          'layout': 'by-type',
        },
      );
      final data = resp.data as Map<String, dynamic>;
      ref.read(restoreResultsProvider.notifier).state = data;
      ref.read(simpleStepProvider.notifier).state = SimpleStep.recover;
    } catch (e) {
      if (!mounted) return;
      final failure = AegisFailure.fromError(e);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('${failure.message} ${failure.nextStep}')),
      );
    } finally {
      if (mounted) setState(() => _isRestoring = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final loc = ref.watch(selectedLocationProvider);
    final status = ref.watch(recoveryStatusProvider);
    final allItems = ref.watch(recoveryItemsProvider);
    final activeCat = ref.watch(scanFilterCategoryProvider);
    final onlyLikely = ref.watch(onlyLikelyRecoverableProvider);
    final hideDupes = ref.watch(hideDuplicatesFragmentsProvider);
    final includeExisting = ref.watch(includeExistingProvider);
    final itemsMeta = ref.watch(recoveryItemsMetaProvider);
    final query = ref.watch(scanSearchQueryProvider).trim().toLowerCase();
    final isGrid = ref.watch(scanViewGridProvider);
    final selectedIds = ref.watch(selectedItemIdsProvider);
    final previewItem = ref.watch(previewItemProvider);
    final destPath =
        ref.watch(destinationPathProvider) ?? _defaultDestinationFor(loc);
    final destValid = ref.watch(destinationValidationProvider);
    final locations = ref.watch(locationsProvider).valueOrNull;
    final bool destIsLowSpace =
        isDestinationDriveLowSpace(destPath, destValid, locations);

    final bool isFinished = status != null &&
        (status.stage == 'completed' ||
            status.stage == 'cancelled' ||
            status.stage == 'failed' ||
            status.stage == 'interrupted' ||
            status.percent >= 100.0);

    // Filter items client-side as well for instant search & category response.
    final filteredItems = allItems.where((item) {
      if (!includeExisting && (item.isExisting || item.isMatchedExisting)) {
        return false;
      }
      if (onlyLikely &&
          item.recoverability != RecoverabilityState.intact &&
          item.recoverability != RecoverabilityState.partial) {
        return false;
      }
      if (hideDupes && (item.isDuplicate || item.isFragment)) {
        return false;
      }
      if (activeCat != 'all' && item.category != activeCat) {
        return false;
      }
      if (query.isNotEmpty &&
          !item.displayName.toLowerCase().contains(query)) {
        return false;
      }
      return true;
    }).toList();

    // Compute category counts reflecting active quality filters.
    final qualityFiltered = allItems.where((item) {
      if (!includeExisting && (item.isExisting || item.isMatchedExisting)) {
        return false;
      }
      if (onlyLikely &&
          item.recoverability != RecoverabilityState.intact &&
          item.recoverability != RecoverabilityState.partial) {
        return false;
      }
      if (hideDupes && (item.isDuplicate || item.isFragment)) {
        return false;
      }
      return true;
    }).toList();

    int countCat(String cat) {
      final serverCounts = itemsMeta?.categoryCounts;
      if (serverCounts != null && serverCounts.containsKey(cat)) {
        return serverCounts[cat] ?? 0;
      }
      return qualityFiltered.where((e) => e.category == cat).length;
    }

    final int allCount = (itemsMeta?.categoryCounts.containsKey('all') ?? false)
        ? (itemsMeta!.categoryCounts['all'] ?? qualityFiltered.length)
        : qualityFiltered.length;

    final categories = [
      AegisFilterCategory(
        id: 'all',
        label: 'All files',
        icon: LucideIcons.layers,
        count: allCount,
      ),
      AegisFilterCategory(
        id: 'photos',
        label: 'Photos',
        icon: LucideIcons.image,
        count: countCat('photos'),
      ),
      AegisFilterCategory(
        id: 'videos',
        label: 'Videos',
        icon: LucideIcons.video,
        count: countCat('videos'),
      ),
      AegisFilterCategory(
        id: 'documents',
        label: 'Documents',
        icon: LucideIcons.fileText,
        count: countCat('documents'),
      ),
      AegisFilterCategory(
        id: 'audio',
        label: 'Audio',
        icon: LucideIcons.music,
        count: countCat('audio'),
      ),
      AegisFilterCategory(
        id: 'archives',
        label: 'Archives',
        icon: LucideIcons.archive,
        count: countCat('archives'),
      ),
    ];

    final int selectedBytes = allItems
        .where((i) => selectedIds.contains(i.id))
        .fold(0, (acc, i) => acc + i.sizeBytes);

    final bool isFailed = status?.stage == 'failed';
    final bool needsAdmin = isFailed &&
        (_needsElevation(_errorMessage) ||
            (status?.errors.any(_needsElevation) ?? false));

    final String stageChip = _stageChipText(status, isFinished);
    final String? stageSub = _stageSubtitle(
      status,
      isFinished,
      filteredItems.isNotEmpty,
      meta: itemsMeta,
      includeExisting: includeExisting,
    );
    final int deletedCountHeadline =
        itemsMeta != null && !includeExisting && itemsMeta.deletedTotalCount > 0
            ? itemsMeta.deletedTotalCount
            : (status?.filesFound ?? qualityFiltered.length);

    return Column(
      children: [
        Expanded(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(28, 24, 28, 12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                AegisProgressHeader(
                  title: isFailed
                      ? (needsAdmin
                          ? 'Drive access needed · ${loc?.displayName ?? 'Location'}'
                          : 'Could not scan ${loc?.displayName ?? 'Location'}')
                      : (isFinished
                          ? 'Scan finished · ${loc?.displayName ?? 'Location'}'
                          : 'Scanning ${loc?.displayName ?? 'Location'}'),
                  stageLabel: stageChip,
                  stageVariant: isFinished
                      ? (isFailed
                          ? AegisChipVariant.warning
                          : AegisChipVariant.success)
                      : AegisChipVariant.primary,
                  subtitle: stageSub,
                  progress: ((status?.percent ?? 0.0) / 100.0).clamp(0.0, 1.0),
                  filesFoundText:
                      '${AegisFormatters.formatCount(deletedCountHeadline)} deleted files found',
                  bytesCheckedText: status != null && status.totalBytes > 0
                      ? '${AegisFormatters.formatBytes(status.bytesScanned)} of ${AegisFormatters.formatBytes(status.totalBytes)} checked'
                      : 'Checking files...',
                  timeLeftText: isFailed
                      ? (needsAdmin
                          ? 'Administrator permission required'
                          : 'Scan stopped')
                      : (isFinished
                          ? 'Ready to recover'
                          : (status?.etaFormatted ?? 'Estimating time left...')),
                  isPaused: _isPaused,
                  isFinished: isFinished,
                  onPauseResume: _togglePause,
                  onStop: _stopScan,
                  isDark: isDark,
                ),
                const SizedBox(height: 18),

                if (_errorMessage != null) ...[
                  _buildErrorBanner(context, isDark),
                  const SizedBox(height: 12),
                ],

                Expanded(
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      // Left FilterPanel
                      SingleChildScrollView(
                        child: AegisFilterPanel(
                          categories: categories,
                          selectedCategoryId: activeCat,
                          onCategorySelected: (id) {
                            ref
                                .read(scanFilterCategoryProvider.notifier)
                                .state = id;
                            _pollOnce();
                          },
                          onlyLikelyRecoverable: onlyLikely,
                          onOnlyLikelyChanged: (val) {
                            ref
                                .read(onlyLikelyRecoverableProvider.notifier)
                                .state = val;
                            _pollOnce();
                          },
                          hideDuplicatesAndFragments: hideDupes,
                          onHideDuplicatesChanged: (val) {
                            ref
                                .read(hideDuplicatesFragmentsProvider.notifier)
                                .state = val;
                            _pollOnce();
                          },
                          showExistingFiles: includeExisting,
                          onShowExistingChanged: (val) {
                            ref.read(includeExistingProvider.notifier).state =
                                val;
                            _pollOnce();
                          },
                          isDark: isDark,
                        ),
                      ),
                      const SizedBox(width: 20),

                      // Centre grid/list
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            _buildToolbar(
                              context,
                              categories
                                  .firstWhere((c) => c.id == activeCat)
                                  .label,
                              filteredItems.length,
                              isGrid,
                              isDark,
                            ),
                            if (loc?.id == 'recycle_bin' ||
                                filteredItems.any((i) =>
                                    i.sourceKind == 'recycle_in_bin' ||
                                    i.sourceKind == 'recycle_emptied')) ...[
                              const SizedBox(height: 10),
                              _buildRecycleUsbNote(context, isDark),
                            ],
                            if (itemsMeta != null &&
                                itemsMeta.matchedExistingCount > 0 &&
                                !includeExisting) ...[
                              const SizedBox(height: 8),
                              _buildMatchedExistingRow(
                                context,
                                itemsMeta.matchedExistingCount,
                                isDark,
                              ),
                            ],
                            const SizedBox(height: 14),
                            Expanded(
                              child: _buildResultsBody(
                                context,
                                filteredItems,
                                isFinished,
                                isGrid,
                                selectedIds,
                                previewItem,
                                isDark,
                                loc: loc,
                                itemsMeta: itemsMeta,
                                includeExisting: includeExisting,
                              ),
                            ),
                          ],
                        ),
                      ),

                      if (previewItem != null) ...[
                        const SizedBox(width: 20),
                        AegisPreviewDrawer(
                          fileName: previewItem.displayName,
                          subtitle: _itemSubtitle(previewItem),
                          statusLabel: _statusLabel(previewItem.recoverability),
                          statusVariant:
                              _statusVariant(previewItem.recoverability),
                          reason: previewItem.reason.isNotEmpty
                              ? previewItem.reason
                              : _defaultReason(previewItem.recoverability),
                          preview: _ItemThumbnail(
                            recoveryId: ref.watch(activeRecoveryIdProvider) ?? '',
                            item: previewItem,
                            cache: _thumbCache,
                            api: ref.watch(apiServiceProvider).client,
                            fallbackIcon: _categoryIcon(previewItem.category),
                            isLarge: true,
                          ),
                          fallbackIcon: _categoryIcon(previewItem.category),
                          canRepair: false,
                          technicalDetails: _technicalMap(previewItem),
                          isDark: isDark,
                        ),
                      ],
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
        if (destIsLowSpace) ...[
          Padding(
            padding: const EdgeInsets.fromLTRB(28, 0, 28, 8),
            child: AegisInfoRow(
              variant: AegisInfoVariant.warning,
              icon: LucideIcons.alertTriangle,
              message:
                  'Low space on this destination drive. Choose another drive with enough room so recovered files fit safely.',
              isDark: isDark,
            ),
          ),
        ],
        AegisActionBar(
          isDark: isDark,
          leading: Text(
            '${selectedIds.length} ${selectedIds.length == 1 ? 'file' : 'files'} selected · ${AegisFormatters.formatBytes(selectedBytes)}',
            style: SimpleTheme.tabularFigures(
              fontSize: 13.5,
              weight: FontWeight.w600,
              color: isDark
                  ? SimpleTheme.textPrimaryDark
                  : SimpleTheme.textPrimaryLight,
            ),
          ),
          saveToPath: destPath,
          onChooseDestination: _pickDestination,
          isDifferentDriveValid: destValid?.isSafeDifferentDrive,
          destinationStatusText: destValid == null
              ? null
              : (destValid.isSafeDifferentDrive
                  ? 'Different drive'
                  : destValid.reason),
          primaryLabel: 'Recover selected',
          primaryLoading: _isRestoring,
          primaryDisabledReason: selectedIds.isEmpty
              ? 'Select at least one file to recover'
              : (destValid != null && !destValid.valid
                  ? destValid.reason
                  : null),
          onPrimaryPressed: selectedIds.isNotEmpty &&
                  (destValid == null || destValid.valid)
              ? _recoverSelected
              : null,
        ),
      ],
    );
  }

  Widget _buildToolbar(
    BuildContext context,
    String catLabel,
    int count,
    bool isGrid,
    bool isDark,
  ) {
    final Color surface =
        isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight;
    final Color border =
        isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight;
    final Color textMuted =
        isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;

    return Row(
      children: [
        Flexible(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 260, minWidth: 120),
            child: SizedBox(
              height: 36,
              child: TextField(
                controller: _searchCtrl,
                onChanged: (v) =>
                    ref.read(scanSearchQueryProvider.notifier).state = v,
                style: SimpleTheme.body(context, isDark: isDark),
                decoration: InputDecoration(
                  hintText: 'Search by file name',
                  hintStyle: SimpleTheme.caption(context, isDark: isDark),
                  prefixIcon: Icon(LucideIcons.search, size: 15, color: textMuted),
                  filled: true,
                  fillColor: surface,
                  contentPadding: const EdgeInsets.symmetric(vertical: 0),
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(AegisTokens.radiusInput),
                    borderSide: BorderSide(color: border),
                  ),
                  enabledBorder: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(AegisTokens.radiusInput),
                    borderSide: BorderSide(color: border),
                  ),
                ),
              ),
            ),
          ),
        ),
        const SizedBox(width: 12),
        Flexible(
          child: Text(
            '$catLabel · ${AegisFormatters.formatCount(count)}',
            style: SimpleTheme.tabularFigures(fontSize: 13, color: textMuted),
            overflow: TextOverflow.ellipsis,
          ),
        ),
        const SizedBox(width: 12),
        IconButton(
          tooltip: 'Grid view',
          icon: Icon(
            LucideIcons.layoutGrid,
            size: 16,
            color: isGrid
                ? (isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight)
                : textMuted,
          ),
          onPressed: () => ref.read(scanViewGridProvider.notifier).state = true,
        ),
        IconButton(
          tooltip: 'List view',
          icon: Icon(
            LucideIcons.list,
            size: 16,
            color: !isGrid
                ? (isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight)
                : textMuted,
          ),
          onPressed: () =>
              ref.read(scanViewGridProvider.notifier).state = false,
        ),
      ],
    );
  }

  Future<void> _restartDeepScan() async {
    final loc = ref.read(selectedLocationProvider);
    final cats = ref.read(selectedCategoriesProvider);
    ref.read(onlyLikelyRecoverableProvider.notifier).state = false;
    ref.read(hideDuplicatesFragmentsProvider.notifier).state = false;
    if (loc == null || cats.isEmpty) {
      await _pollOnce();
      return;
    }
    try {
      final api = ref.read(apiServiceProvider);
      final resp = await api.client.post(
        '/api/recoveries',
        data: {
          'location_id': loc.id,
          'categories': cats.toList(),
        },
      );
      if (!mounted) return;
      final data = resp.data as Map<String, dynamic>;
      final newRecId = data['recovery_id'] as String?;
      if (newRecId != null && newRecId.isNotEmpty) {
        ref.read(activeRecoveryIdProvider.notifier).state = newRecId;
        ref.read(recoveryItemsProvider.notifier).state = const [];
        ref.read(recoveryStatusProvider.notifier).state = null;
        ref.read(selectedItemIdsProvider.notifier).state = const {};
        ref.read(previewItemProvider.notifier).state = null;
        await _pollOnce();
        _startPolling();
      }
    } catch (_) {
      await _pollOnce();
    }
  }

  void _showStopUsingDriveDialog(
    BuildContext context,
    LocationItem? loc,
    bool isDark,
  ) {
    final driveName = loc?.displayName ?? 'this solid-state drive';
    showDialog<void>(
      context: context,
      builder: (ctx) => AegisDialog(
        title: 'Stop using $driveName',
        confirmLabel: 'Got it',
        onConfirm: () => Navigator.of(ctx).pop(),
        isDark: isDark,
        content: Text(
          'Avoid saving downloads, installing updates, or copying new files onto $driveName. '
          'If it is a secondary drive or removable card, eject or stop using it now so surviving deleted data is not overwritten.',
          style: SimpleTheme.bodyMuted(context, isDark: isDark),
        ),
      ),
    );
  }

  Widget _buildResultsBody(
    BuildContext context,
    List<RecoveredFileItem> items,
    bool isFinished,
    bool isGrid,
    Set<String> selectedIds,
    RecoveredFileItem? previewItem,
    bool isDark, {
    LocationItem? loc,
    RecoveryItemsMeta? itemsMeta,
    bool includeExisting = false,
  }) {
    if (items.isEmpty) {
      if (!isFinished) {
        return GridView.builder(
          gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
            crossAxisCount: 3,
            mainAxisSpacing: 14,
            crossAxisSpacing: 14,
            childAspectRatio: 0.92,
          ),
          itemCount: 6,
          itemBuilder: (_, _) => AegisCard(
            isDark: isDark,
            padding: const EdgeInsets.all(10),
            child: Container(
              decoration: BoxDecoration(
                color: isDark ? SimpleTheme.trackDark : SimpleTheme.trackLight,
                borderRadius:
                    BorderRadius.circular(AegisTokens.radiusThumbnail),
              ),
            ),
          ),
        );
      }

      final status = ref.read(recoveryStatusProvider);
      if (status?.stage == 'failed') {
        final needsAdmin = _needsElevation(_errorMessage) ||
            (status?.errors.any(_needsElevation) ?? false);
        return SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
          child: Center(
            child: AegisEmptyState(
              icon: needsAdmin ? LucideIcons.shieldAlert : LucideIcons.alertCircle,
              title: needsAdmin ? 'Drive access needed' : 'Could not scan this drive',
              message: needsAdmin
                  ? 'Aegis needs Windows administrator permission to read raw sectors on this drive. Click Allow drive access and choose Yes on the Windows prompt.'
                  : (status?.errors.isNotEmpty == true
                      ? status!.errors.first
                      : 'The scan could not be completed. Try another drive or disk image.'),
              actions: [
                if (needsAdmin)
                  AegisEmptyAction(
                    label: _isElevating ? 'Enabling...' : 'Allow drive access',
                    isPrimary: true,
                    onPressed: _isElevating ? () {} : _requestElevation,
                  ),
                AegisEmptyAction(
                  label: 'Try another drive',
                  isPrimary: !needsAdmin,
                  onPressed: () => ref.read(simpleStepProvider.notifier).state =
                      SimpleStep.chooseLocation,
                ),
              ],
              isDark: isDark,
            ),
          ),
        );
      }

      if (loc?.isSsd == true && loc?.trimEnabled == true) {
        return SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          child: Center(
            child: AegisEmptyState(
              icon: LucideIcons.folderSearch,
              title: 'No deleted files found on this solid-state drive',
              message:
                  'Solid-state drives clear space that is no longer in use to stay fast. Once a drive has done that, the data cannot be recovered by any software. Hard disks, USB sticks and memory cards usually keep deleted files until something new overwrites them.',
              actions: [
                AegisEmptyAction(
                  label: 'Try another drive',
                  isPrimary: true,
                  onPressed: () => ref.read(simpleStepProvider.notifier).state =
                      SimpleStep.chooseLocation,
                ),
                AegisEmptyAction(
                  label: 'Deep scan',
                  onPressed: _restartDeepScan,
                ),
                AegisEmptyAction(
                  label: 'Stop using the drive',
                  onPressed: () => _showStopUsingDriveDialog(context, loc, isDark),
                ),
                if (itemsMeta != null &&
                    itemsMeta.deletedTotalCount == 0 &&
                    (itemsMeta.existingTotalCount > 0 ||
                        itemsMeta.matchedExistingCount > 0) &&
                    !includeExisting)
                  AegisEmptyAction(
                    label: 'Also show files that still exist',
                    onPressed: () {
                      ref.read(includeExistingProvider.notifier).state = true;
                      _pollOnce();
                    },
                  ),
              ],
              isDark: isDark,
            ),
          ),
        );
      }

      if (itemsMeta != null &&
          itemsMeta.deletedTotalCount == 0 &&
          (itemsMeta.existingTotalCount > 0 ||
              itemsMeta.matchedExistingCount > 0) &&
          !includeExisting) {
        return AegisEmptyState(
          icon: LucideIcons.folderSearch,
          title: 'No deleted files found',
          message:
              'Files that still exist on this drive are hidden by default. You can enable "Also show files that still exist" or pick another drive.',
          actionLabel: 'Also show files that still exist',
          onAction: () {
            ref.read(includeExistingProvider.notifier).state = true;
            _pollOnce();
          },
          isDark: isDark,
        );
      }

      return AegisEmptyState(
        icon: LucideIcons.folderSearch,
        title: 'No recoverable files found',
        message:
            'No deleted files matched your filters here. Try turning off quality filters or checking another drive or disk image.',
        actionLabel: 'Choose another location',
        onAction: () => ref.read(simpleStepProvider.notifier).state =
            SimpleStep.chooseLocation,
        isDark: isDark,
      );
    }

    final recId = ref.watch(activeRecoveryIdProvider) ?? '';
    final api = ref.watch(apiServiceProvider).client;

    final inBin =
        items.where((i) => i.sourceKind == 'recycle_in_bin').toList();
    final emptied =
        items.where((i) => i.sourceKind == 'recycle_emptied').toList();
    final others = items
        .where((i) =>
            i.sourceKind != 'recycle_in_bin' &&
            i.sourceKind != 'recycle_emptied')
        .toList();

    if ((inBin.isNotEmpty || emptied.isNotEmpty) && !isGrid) {
      return AegisCard(
        isDark: isDark,
        child: ListView(
          children: [
            if (inBin.isNotEmpty) ...[
              _buildGroupHeader(context, 'In the Recycle Bin', inBin.length, isDark),
              for (final item in inBin)
                _buildListRow(context, item, selectedIds.contains(item.id),
                    previewItem?.id == item.id, isDark),
            ],
            if (emptied.isNotEmpty) ...[
              _buildGroupHeader(
                  context, 'Emptied from the Recycle Bin', emptied.length, isDark),
              for (final item in emptied)
                _buildListRow(context, item, selectedIds.contains(item.id),
                    previewItem?.id == item.id, isDark),
            ],
            if (others.isNotEmpty) ...[
              _buildGroupHeader(context, 'Deleted files on drive', others.length, isDark),
              for (final item in others)
                _buildListRow(context, item, selectedIds.contains(item.id),
                    previewItem?.id == item.id, isDark),
            ],
          ],
        ),
      );
    }

    if (!isGrid) {
      return AegisCard(
        isDark: isDark,
        child: ListView.separated(
          itemCount: items.length,
          separatorBuilder: (_, _) => Divider(
            height: 1,
            color: isDark ? SimpleTheme.dividerDark : SimpleTheme.dividerLight,
          ),
          itemBuilder: (context, idx) {
            final item = items[idx];
            return _buildListRow(
              context,
              item,
              selectedIds.contains(item.id),
              previewItem?.id == item.id,
              isDark,
            );
          },
        ),
      );
    }

    final double textScale =
        MediaQuery.textScalerOf(context).scale(1.0).clamp(1.0, 2.5);
    return GridView.builder(
      gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 3,
        mainAxisSpacing: 14,
        crossAxisSpacing: 14,
        mainAxisExtent: 204 + (textScale - 1.0) * 72,
      ),
      itemCount: items.length,
      itemBuilder: (context, idx) {
        final item = items[idx];
        final isSelected = selectedIds.contains(item.id);
        final isFocused = previewItem?.id == item.id;
        return AegisFileCard(
          fileName: item.displayName,
          sizeAndDate: _sizeAndDate(item),
          statusLabel: _statusLabel(item.recoverability),
          statusVariant: _statusVariant(item.recoverability),
          opensCorrectly: item.opensCorrectly,
          selected: isSelected,
          focusedItem: isFocused,
          fallbackIcon: _categoryIcon(item.category),
          thumbnail: _ItemThumbnail(
            recoveryId: recId,
            item: item,
            cache: _thumbCache,
            api: api,
            fallbackIcon: _categoryIcon(item.category),
          ),
          isDark: isDark,
          onTap: () => ref.read(previewItemProvider.notifier).state = item,
          onToggleSelect: () => _toggleItem(item.id),
        );
      },
    );
  }

  void _toggleItem(String id) {
    final current = Set<String>.from(ref.read(selectedItemIdsProvider));
    if (current.contains(id)) {
      current.remove(id);
    } else {
      current.add(id);
    }
    ref.read(selectedItemIdsProvider.notifier).state = current;
    final dest = ref.read(destinationPathProvider);
    if (dest != null) {
      _validateDestination(dest);
    }
  }

  bool _needsElevation(String? message) {
    if (message == null) return false;
    final lower = message.toLowerCase();
    return lower.contains('administrator') ||
        lower.contains('access denied') ||
        lower.contains('permission');
  }

  Future<void> _requestElevation() async {
    if (_isElevating) return;
    setState(() => _isElevating = true);
    try {
      final api = ref.read(apiServiceProvider);
      final resp = await api.requestElevation();
      final status = resp['status'] as String? ?? '';
      if (!mounted) return;
      if (status == 'already_elevated') {
        setState(() {
          _isElevating = false;
          _elevationSucceeded = true;
          _errorMessage = 'Full drive access is already enabled.';
        });
        return;
      }
      if (status == 'cancelled') {
        setState(() {
          _isElevating = false;
          _elevationSucceeded = false;
          _errorMessage = resp['message'] as String? ??
              'Permission was not granted. You can click Allow drive access anytime.';
        });
        return;
      }
      setState(() {
        _elevationSucceeded = false;
        _errorMessage =
            'Restarting Aegis with full drive access. Confirm the Windows prompt if shown...';
      });
      final ready = await api.waitForElevatedService();
      if (!mounted) return;
      setState(() {
        _isElevating = false;
        _elevationSucceeded = ready;
        _errorMessage = ready
            ? 'Full drive access is now enabled. Click Scan again to search for deleted files.'
            : 'The service is still restarting. Wait a moment and try scanning again.';
      });
    } catch (e) {
      if (!mounted) return;
      final failure = AegisFailure.fromError(e);
      setState(() {
        _isElevating = false;
        _elevationSucceeded = false;
        _errorMessage = '${failure.message} ${failure.nextStep}';
        _errorDetails = failure.technicalDetail;
      });
    }
  }

  Widget _buildErrorBanner(BuildContext context, bool isDark) {
    final showElevate = !_elevationSucceeded &&
        (_needsElevation(_errorMessage) || _isElevating);
    return AegisCard(
      isDark: isDark,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      child: Row(
        children: [
          Icon(
            _elevationSucceeded
                ? LucideIcons.checkCircle2
                : LucideIcons.alertCircle,
            size: 18,
            color: _elevationSucceeded
                ? (isDark ? SimpleTheme.successDark : SimpleTheme.successLight)
                : (isDark ? SimpleTheme.dangerDark : SimpleTheme.dangerLight),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              _errorMessage!,
              style: SimpleTheme.body(context, isDark: isDark),
            ),
          ),
          if (_elevationSucceeded) ...[
            const SizedBox(width: 8),
            AegisPrimaryButton(
              label: 'Scan again',
              onPressed: () => ref.read(simpleStepProvider.notifier).state =
                  SimpleStep.chooseLocation,
              isDark: isDark,
            ),
          ] else if (showElevate) ...[
            const SizedBox(width: 8),
            AegisPrimaryButton(
              label: _isElevating ? 'Enabling...' : 'Allow drive access',
              loading: _isElevating,
              onPressed: _isElevating ? null : _requestElevation,
              isDark: isDark,
            ),
          ],
          if (_errorDetails != null) ...[
            const SizedBox(width: 8),
            AegisSecondaryButton(
              label: 'Copy details for support',
              onPressed: () {
                Clipboard.setData(ClipboardData(text: _errorDetails!));
              },
              isDark: isDark,
            ),
          ],
        ],
      ),
    );
  }

  String _stageChipText(RecoveryStatus? status, bool isFinished) {
    if (status?.stage == 'interrupted') return 'Disconnected';
    if (status?.stage == 'cancelled') return 'Stopped';
    if (status?.stage == 'failed') {
      final needsAdmin = _needsElevation(_errorMessage) ||
          (status?.errors.any(_needsElevation) ?? false);
      return needsAdmin ? 'Permission needed' : 'Scan failed';
    }
    if (isFinished) return 'Scan finished';
    final pct = (status?.percent ?? 0).round();
    final stage = status?.stage ?? 'quick';
    if (stage.contains('deep')) return 'Deep scan · $pct%';
    return 'Quick scan · $pct%';
  }

  Widget _buildRecycleUsbNote(BuildContext context, bool isDark) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight,
        borderRadius: BorderRadius.circular(AegisTokens.radiusInput),
        border: Border.all(
          color: isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight,
        ),
      ),
      child: Row(
        children: [
          Icon(
            LucideIcons.info,
            size: 15,
            color: isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight,
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              'Files deleted from USB drives and memory cards skip the Recycle Bin. Scan the drive directly to look for them.',
              style: SimpleTheme.caption(context, isDark: isDark),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildMatchedExistingRow(
      BuildContext context, int count, bool isDark) {
    return Row(
      children: [
        Icon(
          LucideIcons.layers,
          size: 14,
          color: isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight,
        ),
        const SizedBox(width: 6),
        Text(
          '${AegisFormatters.formatCount(count)} matched files that still exist',
          style: SimpleTheme.caption(context, isDark: isDark),
        ),
        const SizedBox(width: 8),
        TextButton(
          onPressed: () {
            ref.read(includeExistingProvider.notifier).state = true;
            _pollOnce();
          },
          style: TextButton.styleFrom(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
            minimumSize: Size.zero,
            tapTargetSize: MaterialTapTargetSize.shrinkWrap,
          ),
          child: const Text('Show', style: TextStyle(fontSize: 12)),
        ),
      ],
    );
  }

  Widget _buildGroupHeader(
      BuildContext context, String title, int count, bool isDark) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      color: isDark
          ? SimpleTheme.trackDark.withValues(alpha: 0.4)
          : SimpleTheme.trackLight.withValues(alpha: 0.6),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(
            title,
            style: SimpleTheme.caption(
              context,
              isDark: isDark,
            ).copyWith(fontWeight: FontWeight.w700),
          ),
          Text(
            AegisFormatters.formatCount(count),
            style: SimpleTheme.caption(context, isDark: isDark),
          ),
        ],
      ),
    );
  }

  Widget _buildListRow(
    BuildContext context,
    RecoveredFileItem item,
    bool selected,
    bool focused,
    bool isDark,
  ) {
    return ListTile(
      selected: focused,
      leading: Checkbox(
        value: selected,
        onChanged: (_) => _toggleItem(item.id),
      ),
      title: Text(
        item.displayName,
        style: SimpleTheme.body(
          context,
          isDark: isDark,
          weight: FontWeight.w600,
        ),
      ),
      subtitle: Text(
        _itemSubtitle(item),
        style: SimpleTheme.caption(context, isDark: isDark),
      ),
      trailing: AegisChip(
        label: _statusLabel(item.recoverability),
        variant: _statusVariant(item.recoverability),
        isDark: isDark,
      ),
      onTap: () => ref.read(previewItemProvider.notifier).state = item,
    );
  }

  String? _stageSubtitle(
    RecoveryStatus? status,
    bool isFinished,
    bool hasItems, {
    RecoveryItemsMeta? meta,
    bool includeExisting = false,
  }) {
    if (status?.stage == 'interrupted') {
      return status?.errors.isNotEmpty == true
          ? status!.errors.first
          : 'Scanning stopped because the drive or folder became unavailable.';
    }
    if (status?.stage == 'failed') {
      return status?.errors.isNotEmpty == true
          ? status!.errors.first
          : 'Scan could not be completed. Start Aegis with administrator rights and try again.';
    }
    if (isFinished) {
      if (meta != null && !includeExisting && meta.deletedTotalCount > 0) {
        return 'Found ${AegisFormatters.formatCount(meta.deletedTotalCount)} deleted files '
            '(${AegisFormatters.formatCount(meta.fsDeletedCount)} recovered from entries, '
            '${AegisFormatters.formatCount(meta.carvedCount)} found in free space)';
      }
      return 'All stages complete.';
    }
    if (hasItems && (status?.stage.contains('deep') ?? false)) {
      return 'Quick scan finished. Deleted files below are ready to recover now.';
    }
    return null;
  }

  String _sizeAndDate(RecoveredFileItem item) {
    final size = AegisFormatters.formatBytes(item.sizeBytes);
    final date = _formatDate(item.modifiedDate);
    return '$size · $date';
  }

  String _itemSubtitle(RecoveredFileItem item) {
    final cat = item.category.isEmpty
        ? 'File'
        : '${item.category[0].toUpperCase()}${item.category.substring(1)}';
    return '$cat · ${_sizeAndDate(item)}';
  }

  String _formatDate(String? iso) {
    if (iso == null || iso.isEmpty) return 'date unknown';
    final dt = DateTime.tryParse(iso);
    if (dt == null) return iso;
    return DateFormat('dd MMM yyyy').format(dt);
  }

  String _statusLabel(RecoverabilityState s) {
    switch (s) {
      case RecoverabilityState.intact:
        return 'Likely recoverable';
      case RecoverabilityState.partial:
        return 'Partly damaged';
      case RecoverabilityState.metadataOnly:
      case RecoverabilityState.likelyErased:
        return 'Probably lost';
    }
  }

  AegisChipVariant _statusVariant(RecoverabilityState s) {
    switch (s) {
      case RecoverabilityState.intact:
        return AegisChipVariant.success;
      case RecoverabilityState.partial:
        return AegisChipVariant.warning;
      case RecoverabilityState.metadataOnly:
      case RecoverabilityState.likelyErased:
        return AegisChipVariant.neutral;
    }
  }

  String _defaultReason(RecoverabilityState s) {
    switch (s) {
      case RecoverabilityState.intact:
        return 'All of this file is still on the drive and ready to recover.';
      case RecoverabilityState.partial:
        return 'Part of this file was overwritten. Some data may be missing.';
      case RecoverabilityState.metadataOnly:
      case RecoverabilityState.likelyErased:
        return 'The file data appears to have been overwritten or erased.';
    }
  }

  IconData _categoryIcon(String category) {
    switch (category) {
      case 'photos':
        return LucideIcons.image;
      case 'videos':
        return LucideIcons.video;
      case 'audio':
        return LucideIcons.music;
      case 'archives':
        return LucideIcons.archive;
      default:
        return LucideIcons.fileText;
    }
  }

  Map<String, String> _technicalMap(RecoveredFileItem item) {
    final map = <String, String>{
      'Category': item.category,
      'Size': '${item.sizeBytes} B',
      'Confidence': '${(item.validationScore * 100).round()}%',
    };
    item.expertDetails.forEach((k, v) {
      map[k] = v.toString();
    });
    return map;
  }
}

class _ItemThumbnail extends StatefulWidget {
  final String recoveryId;
  final RecoveredFileItem item;
  final ThumbnailCache cache;
  final Dio api;
  final IconData fallbackIcon;
  final bool isLarge;

  const _ItemThumbnail({
    required this.recoveryId,
    required this.item,
    required this.cache,
    required this.api,
    required this.fallbackIcon,
    this.isLarge = false,
  });

  @override
  State<_ItemThumbnail> createState() => _ItemThumbnailState();
}

class _ItemThumbnailState extends State<_ItemThumbnail> {
  Uint8List? _bytes;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void didUpdateWidget(covariant _ItemThumbnail oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.item.id != widget.item.id) {
      _bytes = null;
      _load();
    }
  }

  Future<void> _load() async {
    if (widget.item.category != 'photos' || widget.recoveryId.isEmpty) return;
    final key = '${widget.recoveryId}:${widget.item.id}';
    final cached = widget.cache.get(key);
    if (cached != null) {
      if (mounted) setState(() => _bytes = cached);
      return;
    }
    try {
      final resp = await widget.api.get<List<int>>(
        '/api/recoveries/${widget.recoveryId}/items/${widget.item.id}/thumbnail',
        options: Options(responseType: ResponseType.bytes),
      );
      if (resp.data != null && resp.data!.isNotEmpty) {
        final data = Uint8List.fromList(resp.data!);
        widget.cache.put(key, data);
        if (mounted) setState(() => _bytes = data);
      }
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    if (_bytes != null) {
      return Image.memory(
        _bytes!,
        fit: BoxFit.cover,
        errorBuilder: (_, _, _) => Center(
          child: Icon(widget.fallbackIcon, size: widget.isLarge ? 44 : 32),
        ),
      );
    }
    return Center(
      child: Icon(
        widget.fallbackIcon,
        size: widget.isLarge ? 44 : 32,
        color: SimpleTheme.textMutedLight,
      ),
    );
  }
}
