import 'package:aegis_ui/aegis_ui.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../models/aegis_failure.dart';
import '../../models/simple_recovery_models.dart';
import '../../providers/session_state.dart';
import '../../providers/simple_recovery_providers.dart';

/// Screen 1 of Simple Mode (v3): "Where did you lose your files?"
class ChooseLocationView extends ConsumerStatefulWidget {
  const ChooseLocationView({super.key});

  @override
  ConsumerState<ChooseLocationView> createState() => _ChooseLocationViewState();
}

class _ChooseLocationViewState extends ConsumerState<ChooseLocationView> {
  bool _startingScan = false;
  String? _startError;
  LocationItem? _customFolderItem;
  LocationItem? _diskImageItem;

  static const _categories = <(String, String)>[
    ('photos', 'Photos'),
    ('videos', 'Videos'),
    ('documents', 'Documents'),
    ('audio', 'Audio'),
    ('archives', 'Archives'),
  ];

  void _selectLocation(LocationItem loc) {
    ref.read(selectedLocationProvider.notifier).state = loc;
    final cats = ref.read(selectedCategoriesProvider);
    if (cats.isNotEmpty) {
      ref.read(sessionStateProvider.notifier).selectLocation(loc, cats);
    }
    setState(() => _startError = null);
  }

  Future<void> _registerCustomLocation(
    String path, {
    required bool isImage,
  }) async {
    setState(() => _startError = null);
    try {
      final api = ref.read(apiServiceProvider);
      final resp = await api.client.post(
        '/api/locations/custom',
        data: {'folder_path': path},
      );
      if (!mounted) return;
      final registered = LocationItem.fromJson(
        resp.data as Map<String, dynamic>,
      );
      setState(() {
        if (isImage) {
          _diskImageItem = registered;
        } else {
          _customFolderItem = registered;
        }
      });
      _selectLocation(registered);
    } catch (e) {
      if (!mounted) return;
      final failure = AegisFailure.fromError(e);
      setState(() => _startError = '${failure.message} ${failure.nextStep}');
    }
  }

  Future<void> _pickFolder() async {
    final path = await FilePicker.platform.getDirectoryPath(
      dialogTitle: 'Choose a folder to search',
    );
    if (path == null || path.isEmpty) return;
    await _registerCustomLocation(path, isImage: false);
  }

  Future<void> _pickDiskImage() async {
    final result = await FilePicker.platform.pickFiles(
      dialogTitle: 'Open a disk image',
      type: FileType.custom,
      allowedExtensions: const ['img', 'dd', 'raw', 'iso', 'e01'],
    );
    final filePath = result?.files.single.path;
    if (filePath == null || filePath.isEmpty) return;
    await _registerCustomLocation(filePath, isImage: true);
  }

  Future<void> _startScan() async {
    final loc = ref.read(selectedLocationProvider);
    final cats = ref.read(selectedCategoriesProvider);
    if (loc == null || cats.isEmpty) return;

    setState(() {
      _startingScan = true;
      _startError = null;
    });

    try {
      final api = ref.read(apiServiceProvider);
      final resp = await api.client.post(
        '/api/recoveries',
        data: {
          'location_id': loc.id,
          'categories': cats.toList(),
        },
      );

      final data = resp.data as Map<String, dynamic>;
      final recoveryId = data['recovery_id'] as String;

      ref.read(activeRecoveryIdProvider.notifier).state = recoveryId;
      ref.read(recoveryItemsProvider.notifier).state = const [];
      ref.read(recoveryStatusProvider.notifier).state = null;
      ref.read(selectedItemIdsProvider.notifier).state = const {};
      ref.read(previewItemProvider.notifier).state = null;
      ref.read(restoreResultsProvider.notifier).state = null;

      final notifier = ref.read(sessionStateProvider.notifier);
      notifier.selectLocation(loc, cats);
      notifier.startScan(recoveryId);

      ref.read(simpleStepProvider.notifier).state = SimpleStep.scanAndReview;
    } catch (e) {
      final failure = AegisFailure.fromError(e);
      setState(() => _startError = '${failure.message} ${failure.nextStep}');
    } finally {
      if (mounted) setState(() => _startingScan = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final locationsAsync = ref.watch(locationsProvider);
    final selectedLoc = ref.watch(selectedLocationProvider);
    final selectedCats = ref.watch(selectedCategoriesProvider);

    final String primaryLabel = selectedLoc != null
        ? 'Scan ${selectedLoc.displayName}'
        : 'Choose where to look';

    final String? disabledReason = selectedLoc == null
        ? 'Choose a drive, folder, or disk image first'
        : (selectedCats.isEmpty
            ? 'Select at least one file type to look for'
            : null);

    return Column(
      children: [
        Expanded(
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(40, 24, 40, 28),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 920),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      'Where did you lose your files?',
                      style: SimpleTheme.pageTitle(context, isDark: isDark),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Aegis looks for deleted files that are still on the drive, and lets you preview them before you recover anything.',
                      style: SimpleTheme.bodyMuted(context, isDark: isDark),
                    ),
                    const SizedBox(height: 22),

                    // Drive list card
                    locationsAsync.when(
                      loading: () => _buildLoadingSkeleton(isDark),
                      error: (err, _) => _buildErrorCard(context, err, isDark),
                      data: (locations) {
                        final drives = locations
                            .where((l) => l.type == LocationType.drive)
                            .toList()
                          ..sort((a, b) {
                            if (a.isRemovable == b.isRemovable) return 0;
                            return a.isRemovable ? -1 : 1;
                          });
                        final recycleBin = locations
                            .where((l) => l.type == LocationType.recycleBin)
                            .firstOrNull;
                        final desktop = locations
                            .where((l) => l.type == LocationType.desktop)
                            .firstOrNull;

                        return Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            if (drives.isNotEmpty)
                              AegisCard(
                                isDark: isDark,
                                child: Column(
                                  children: [
                                    for (int i = 0; i < drives.length; i++) ...[
                                      if (i > 0)
                                        Divider(
                                          height: 1,
                                          color: isDark
                                              ? SimpleTheme.dividerDark
                                              : SimpleTheme.dividerLight,
                                        ),
                                      _buildDriveRow(
                                        drives[i],
                                        selectedLoc?.id == drives[i].id,
                                        isDark,
                                      ),
                                    ],
                                  ],
                                ),
                              )
                            else
                              AegisCard(
                                isDark: isDark,
                                padding: const EdgeInsets.all(24),
                                child: const AegisEmptyState(
                                  icon: LucideIcons.hardDrive,
                                  title: 'No drives detected',
                                  message:
                                      'Connect a drive or choose a folder or disk image below.',
                                ),
                              ),

                            if (selectedLoc != null &&
                                selectedLoc.isSsd &&
                                selectedLoc.trimEnabled) ...[
                              const SizedBox(height: 12),
                              AegisInfoRow(
                                variant: AegisInfoVariant.neutral,
                                isWarning: false,
                                message:
                                    'This is a solid-state drive. Recently deleted files can often still be found, but older ones may be gone for good. For the best chance, stop using this drive now.',
                                linkLabel: 'Why is this?',
                                expandedBody:
                                    'Solid-state drives clear space that is no longer in use to stay fast. Once a drive has done that, the data cannot be recovered by any software. Hard disks, USB sticks and memory cards usually keep deleted files until something new overwrites them.',
                                isDark: isDark,
                              ),
                            ],

                            const SizedBox(height: 22),
                            Text(
                              'OTHER PLACES',
                              style: TextStyle(
                                fontFamily: SimpleTheme.fontFamily,
                                fontFamilyFallback: SimpleTheme.fontFallbacks,
                                fontSize: 11.5,
                                fontWeight: FontWeight.w600,
                                letterSpacing: 0.7,
                                color: isDark
                                    ? SimpleTheme.textMutedDark
                                    : SimpleTheme.textMutedLight,
                              ),
                            ),
                            const SizedBox(height: 10),
                            Row(
                              children: [
                                Expanded(
                                  child: AegisPlaceTile(
                                    icon: LucideIcons.trash2,
                                    title: 'Recycle Bin',
                                    subtitle: 'Deleted on this computer',
                                    selected: recycleBin != null &&
                                        selectedLoc?.id == recycleBin.id,
                                    isDark: isDark,
                                    onTap: recycleBin != null
                                        ? () => _selectLocation(recycleBin)
                                        : null,
                                  ),
                                ),
                                const SizedBox(width: 12),
                                Expanded(
                                  child: AegisPlaceTile(
                                    icon: LucideIcons.monitor,
                                    title: 'Desktop',
                                    subtitle: 'Your desktop folder',
                                    selected: desktop != null &&
                                        selectedLoc?.id == desktop.id,
                                    isDark: isDark,
                                    onTap: desktop != null
                                        ? () => _selectLocation(desktop)
                                        : null,
                                  ),
                                ),
                                const SizedBox(width: 12),
                                Expanded(
                                  child: AegisPlaceTile(
                                    icon: LucideIcons.folder,
                                    title: _customFolderItem != null
                                        ? _customFolderItem!.displayName
                                        : 'Choose a folder...',
                                    subtitle: _customFolderItem != null
                                        ? _customFolderItem!.subtitle
                                        : 'Search one place',
                                    selected: _customFolderItem != null &&
                                        selectedLoc?.id == _customFolderItem!.id,
                                    isDark: isDark,
                                    onTap: _pickFolder,
                                  ),
                                ),
                                const SizedBox(width: 12),
                                Expanded(
                                  child: AegisPlaceTile(
                                    icon: LucideIcons.disc,
                                    title: _diskImageItem != null
                                        ? _diskImageItem!.displayName
                                        : 'Open a disk image...',
                                    subtitle: _diskImageItem != null
                                        ? _diskImageItem!.subtitle
                                        : '.img, .dd, .raw',
                                    selected: _diskImageItem != null &&
                                        selectedLoc?.id == _diskImageItem!.id,
                                    isDark: isDark,
                                    onTap: _pickDiskImage,
                                  ),
                                ),
                              ],
                            ),
                          ],
                        );
                      },
                    ),

                    const SizedBox(height: 22),
                    Row(
                      children: [
                        Text(
                          'Looking for',
                          style: SimpleTheme.bodyMuted(context, isDark: isDark),
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Wrap(
                            spacing: 8,
                            runSpacing: 8,
                            children: _categories.map((cat) {
                              final isSelected = selectedCats.contains(cat.$1);
                              return AegisTypeChip(
                                label: cat.$2,
                                selected: isSelected,
                                isDark: isDark,
                                onTap: () {
                                  final next = Set<String>.from(selectedCats);
                                  if (isSelected) {
                                    next.remove(cat.$1);
                                  } else {
                                    next.add(cat.$1);
                                  }
                                  ref
                                      .read(selectedCategoriesProvider.notifier)
                                      .state = next;
                                },
                              );
                            }).toList(),
                          ),
                        ),
                      ],
                    ),

                    if (_startError != null) ...[
                      const SizedBox(height: 16),
                      AegisInfoRow(
                        message: _startError!,
                        icon: LucideIcons.alertCircle,
                        isDark: isDark,
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
        AegisActionBar(
          isDark: isDark,
          leading: Row(
            children: [
              Icon(
                LucideIcons.shieldCheck,
                size: 18,
                color:
                    isDark ? SimpleTheme.successDark : SimpleTheme.successLight,
              ),
              const SizedBox(width: 10),
              Flexible(
                child: Text(
                  'Aegis only reads your drive. Nothing on it is ever changed.',
                  style: SimpleTheme.bodyMuted(context, isDark: isDark),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            ],
          ),
          primaryLabel: primaryLabel,
          primaryLoading: _startingScan,
          primaryDisabledReason: disabledReason,
          onPrimaryPressed:
              (selectedLoc != null && selectedCats.isNotEmpty)
                  ? _startScan
                  : null,
        ),
      ],
    );
  }

  Widget _buildDriveRow(LocationItem loc, bool selected, bool isDark) {
    final fs = loc.filesystem ?? '';
    final sizeText = AegisFormatters.formatBytes(loc.sizeBytes);
    final subtitle = fs.isNotEmpty ? '$fs · $sizeText' : loc.subtitle;
    final freeText = '${AegisFormatters.formatBytes(loc.freeBytes)} free';

    return AegisDriveRow(
      name: loc.displayName,
      subtitle: subtitle,
      icon: loc.isRemovable ? LucideIcons.usb : LucideIcons.hardDrive,
      driveTypeLabel: loc.driveTypeChip,
      isLowSpace: loc.isLowSpace,
      usedRatio: loc.usedRatio,
      freeText: freeText,
      selected: selected,
      isDark: isDark,
      onTap: () => _selectLocation(loc),
    );
  }

  Widget _buildLoadingSkeleton(bool isDark) {
    final Color track =
        isDark ? SimpleTheme.trackDark : SimpleTheme.trackLight;
    return AegisCard(
      isDark: isDark,
      child: Column(
        children: List.generate(3, (i) {
          return Container(
            height: AegisTokens.heightDriveRow,
            padding: const EdgeInsets.symmetric(horizontal: 20),
            decoration: BoxDecoration(
              border: i > 0
                  ? Border(
                      top: BorderSide(
                        color: isDark
                            ? SimpleTheme.dividerDark
                            : SimpleTheme.dividerLight,
                      ),
                    )
                  : null,
            ),
            child: Row(
              children: [
                Container(
                  width: 38,
                  height: 38,
                  decoration: BoxDecoration(
                    color: track,
                    borderRadius:
                        BorderRadius.circular(AegisTokens.radiusIconTile),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(width: 180, height: 12, color: track),
                      const SizedBox(height: 6),
                      Container(width: 110, height: 10, color: track),
                    ],
                  ),
                ),
              ],
            ),
          );
        }),
      ),
    );
  }

  Widget _buildErrorCard(BuildContext context, Object err, bool isDark) {
    final failure = err is AegisFailure ? err : AegisFailure.fromError(err);
    return AegisCard(
      isDark: isDark,
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(
                LucideIcons.alertCircle,
                size: 20,
                color: isDark ? SimpleTheme.dangerDark : SimpleTheme.dangerLight,
              ),
              const SizedBox(width: 10),
              Text(
                'Could not load drives',
                style: SimpleTheme.sectionHeader(context, isDark: isDark),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            '${failure.message} ${failure.nextStep}',
            style: SimpleTheme.bodyMuted(context, isDark: isDark),
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              AegisPrimaryButton(
                label: 'Try again',
                onPressed: () => ref.invalidate(locationsProvider),
                isDark: isDark,
              ),
              const SizedBox(width: 10),
              AegisSecondaryButton(
                label: 'Copy details for support',
                onPressed: () {
                  Clipboard.setData(
                    ClipboardData(
                      text: '${failure.title}\n${failure.technicalDetail ?? failure.message}',
                    ),
                  );
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(
                      content: Text('Support details copied to clipboard.'),
                    ),
                  );
                },
                isDark: isDark,
              ),
            ],
          ),
        ],
      ),
    );
  }
}
