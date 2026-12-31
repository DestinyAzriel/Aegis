// Golden screenshot capture test.
// Renders every key Simple Mode screen in light, dark, high-contrast and 150%
// text scale and writes pixel-accurate PNGs to docs/screenshots/.
// Run with: flutter test test/golden_screens_test.dart
import 'dart:io';
import 'package:aegis_ui/aegis_ui.dart';
import 'dart:ui' as ui;
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:aegis_forensic_desktop/models/simple_recovery_models.dart';
import 'package:aegis_forensic_desktop/providers/simple_recovery_providers.dart';
import 'package:aegis_forensic_desktop/widgets/simple_shell.dart';
import 'package:aegis_forensic_desktop/widgets/splash_screen.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  final screenshotsDir = Directory('../docs/screenshots');
  if (!screenshotsDir.existsSync()) {
    screenshotsDir.createSync(recursive: true);
  }

  const mockLocations = [
    LocationItem(
      id: 'drive_c',
      type: LocationType.drive,
      displayName: 'Local Disk (C:)',
      subtitle: '238 GB · 1.4 GB free',
      sizeBytes: 238 * 1024 * 1024 * 1024,
      freeBytes: 1500000000,
      driveType: 'ssd',
      isSystem: true,
      isSsd: true,
      trimEnabled: true,
    ),
    LocationItem(
      id: 'drive_d',
      type: LocationType.drive,
      displayName: 'Data (D:)',
      subtitle: '149 GB · 112 GB free',
      sizeBytes: 149 * 1024 * 1024 * 1024,
      freeBytes: 112 * 1024 * 1024 * 1024,
    ),
    LocationItem(
      id: 'drive_e',
      type: LocationType.drive,
      displayName: 'SanDisk USB (E:)',
      subtitle: '29.8 GB · removable',
      sizeBytes: 30 * 1024 * 1024 * 1024,
      freeBytes: 25 * 1024 * 1024 * 1024,
      isRemovable: true,
    ),
  ];

  final List<RecoveredFileItem> sampleItems = [
    const RecoveredFileItem(
      id: 'item-01',
      displayName: 'IMG_4281.jpg',
      category: 'photos',
      sizeBytes: 3450000,
      recoverability: RecoverabilityState.intact,
      overwrittenPercent: 0.0,
      originalPath: r'C:\Users\User\Pictures\IMG_4281.jpg',
      modifiedDate: '2026-05-14T10:30:00Z',
      reason: 'All clusters contiguous and checksum valid',
    ),
    const RecoveredFileItem(
      id: 'item-02',
      displayName: 'Family_Video_2026.mp4',
      category: 'videos',
      sizeBytes: 48900000,
      recoverability: RecoverabilityState.partial,
      overwrittenPercent: 0.15,
      originalPath: r'C:\Users\User\Videos\Family_Video_2026.mp4',
      modifiedDate: '2026-06-20T14:15:00Z',
      reason: 'Header intact, end stream has 15% overwritten sectors',
    ),
    const RecoveredFileItem(
      id: 'item-03',
      displayName: 'Annual_Tax_Report.pdf',
      category: 'documents',
      sizeBytes: 1250000,
      recoverability: RecoverabilityState.likelyErased,
      overwrittenPercent: 0.82,
      originalPath: r'C:\Users\User\Documents\Annual_Tax_Report.pdf',
      modifiedDate: '2026-04-10T09:00:00Z',
      reason: 'Cluster run reassigned; majority overwritten',
    ),
    const RecoveredFileItem(
      id: 'item-04',
      displayName: 'Audio_Recording_001.mp3',
      category: 'audio',
      sizeBytes: 4200000,
      recoverability: RecoverabilityState.intact,
      overwrittenPercent: 0.0,
      originalPath: r'C:\Users\User\Music\Audio_Recording_001.mp3',
      modifiedDate: '2026-07-01T12:00:00Z',
      reason: 'All clusters intact',
    ),
  ];

  Future<void> captureScreen({
    required WidgetTester tester,
    required Widget widget,
    required String filename,
    required ThemeData theme,
    List<Override> overrides = const [],
    double textScale = 1.0,
    Size size = const Size(1280, 800),
  }) async {
    tester.view.physicalSize = size;
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);

    final boundaryKey = GlobalKey();

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          locationsProvider.overrideWith((ref) => Future.value(mockLocations)),
          ...overrides,
        ],
        child: MaterialApp(
          theme: theme,
          debugShowCheckedModeBanner: false,
          home: MediaQuery(
            data: MediaQueryData(
              size: size,
              textScaler: TextScaler.linear(textScale),
            ),
            child: RepaintBoundary(
              key: boundaryKey,
              child: Scaffold(
                body: widget,
              ),
            ),
          ),
        ),
      ),
    );

    // Pump multiple frames to settle builds without waiting on indefinite timers
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    await tester.pump(const Duration(milliseconds: 100));

    final boundary =
        boundaryKey.currentContext!.findRenderObject() as RenderRepaintBoundary;
    await tester.runAsync(() async {
      final image = await boundary.toImage(pixelRatio: 1.0);
      final byteData = await image.toByteData(format: ui.ImageByteFormat.png);
      final pngBytes = byteData!.buffer.asUint8List();

      final file = File('${screenshotsDir.path}/$filename.png');
      file.writeAsBytesSync(pngBytes);
      expect(file.existsSync(), isTrue);
    });
  }

  group('AegisRecover Screenshot Capture at 1280x800', () {
    // ── CHOOSE LOCATION ──────────────────────────────────────────────────────
    testWidgets('1. Choose Location - Light Theme 100%', (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '01_choose_location_light_100',
        theme: SimpleTheme.lightTheme,
      );
    });

    testWidgets('2. Choose Location - Dark Theme 100%', (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '02_choose_location_dark_100',
        theme: SimpleTheme.darkTheme,
      );
    });

    testWidgets('3. Choose Location - High Contrast 100%', (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '03_choose_location_high_contrast_100',
        theme: SimpleTheme.highContrastTheme,
      );
    });

    testWidgets('4. Choose Location - Light Theme 150% Text Scale',
        (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '04_choose_location_light_150',
        theme: SimpleTheme.lightTheme,
        textScale: 1.5,
      );
    });

    testWidgets('4b. Choose Location - 960x600 Minimum Viewport',
        (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '04b_choose_location_960x600',
        theme: SimpleTheme.lightTheme,
        size: const Size(960, 600),
      );
    });

    // ── SCANNING ─────────────────────────────────────────────────────────────
    testWidgets('5. Scanning Screen - Light Theme 100%', (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '05_scanning_midscan_light_100',
        theme: SimpleTheme.lightTheme,
        overrides: [
          simpleStepProvider.overrideWith((ref) => SimpleStep.scanAndReview),
          selectedLocationProvider.overrideWith((ref) => mockLocations.first),
          recoveryStatusProvider.overrideWith((ref) => const RecoveryStatus(
                recoveryId: 'rec-123',
                locationId: 'drive_c',
                stage: 'Carving files from unallocated clusters',
                percent: 45.0,
                bytesScanned: 45000000000,
                totalBytes: 100000000000,
                etaSeconds: 62,
                etaFormatted: '1 min remaining',
                filesFound: 48,
                categoryCounts: {'photos': 24, 'videos': 8, 'documents': 16},
              )),
          recoveryItemsProvider.overrideWith((ref) => sampleItems),
        ],
      );
    });

    testWidgets('6. Scanning Screen - Dark Theme 100%', (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '06_scanning_midscan_dark_100',
        theme: SimpleTheme.darkTheme,
        overrides: [
          simpleStepProvider.overrideWith((ref) => SimpleStep.scanAndReview),
          selectedLocationProvider.overrideWith((ref) => mockLocations.first),
          recoveryStatusProvider.overrideWith((ref) => const RecoveryStatus(
                recoveryId: 'rec-123',
                locationId: 'drive_c',
                stage: 'Carving files from unallocated clusters',
                percent: 45.0,
                bytesScanned: 45000000000,
                totalBytes: 100000000000,
                etaSeconds: 62,
                etaFormatted: '1 min remaining',
                filesFound: 48,
                categoryCounts: {'photos': 24, 'videos': 8, 'documents': 16},
              )),
          recoveryItemsProvider.overrideWith((ref) => sampleItems),
        ],
      );
    });

    // ── RESULTS ──────────────────────────────────────────────────────────────
    testWidgets('7. Results Screen (Preview Open & All Badges) - Light 100%',
        (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '07_results_preview_open_light_100',
        theme: SimpleTheme.lightTheme,
        overrides: [
          simpleStepProvider.overrideWith((ref) => SimpleStep.scanAndReview),
          recoveryItemsProvider.overrideWith((ref) => sampleItems),
          previewItemProvider.overrideWith((ref) => sampleItems.first),
          selectedItemIdsProvider.overrideWith((ref) => {'item-01', 'item-02'}),
        ],
      );
    });

    testWidgets('8. Results Screen - Dark Theme 100%', (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '08_results_dark_100',
        theme: SimpleTheme.darkTheme,
        overrides: [
          simpleStepProvider.overrideWith((ref) => SimpleStep.scanAndReview),
          recoveryItemsProvider.overrideWith((ref) => sampleItems),
          previewItemProvider.overrideWith((ref) => sampleItems[1]),
          selectedItemIdsProvider.overrideWith((ref) => {'item-01'}),
        ],
      );
    });

    testWidgets('9. Results Screen - High Contrast Theme 100%', (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '09_results_high_contrast_100',
        theme: SimpleTheme.highContrastTheme,
        overrides: [
          simpleStepProvider.overrideWith((ref) => SimpleStep.scanAndReview),
          recoveryItemsProvider.overrideWith((ref) => sampleItems),
          previewItemProvider.overrideWith((ref) => sampleItems[2]),
        ],
      );
    });

    testWidgets('10. Results Screen - Light Theme 150% Text Scale',
        (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '10_results_light_150',
        theme: SimpleTheme.lightTheme,
        textScale: 1.5,
        overrides: [
          simpleStepProvider.overrideWith((ref) => SimpleStep.scanAndReview),
          recoveryItemsProvider.overrideWith((ref) => sampleItems),
          previewItemProvider.overrideWith((ref) => sampleItems.first),
        ],
      );
    });

    testWidgets('11. Results Screen - Empty State (No Files Found)',
        (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '11_results_empty_state_light_100',
        theme: SimpleTheme.lightTheme,
        overrides: [
          simpleStepProvider.overrideWith((ref) => SimpleStep.scanAndReview),
          recoveryStatusProvider.overrideWith((ref) => const RecoveryStatus(
                recoveryId: 'rec-empty',
                locationId: 'drive_e',
                stage: 'completed',
                percent: 100.0,
                bytesScanned: 1024,
                totalBytes: 1024,
                etaFormatted: '',
                filesFound: 0,
                categoryCounts: {},
              )),
          recoveryItemsProvider
              .overrideWith((ref) => <RecoveredFileItem>[]),
          previewItemProvider.overrideWith((ref) => null),
        ],
      );
    });

    // ── DONE ─────────────────────────────────────────────────────────────────
    testWidgets('12. Done Screen - Light Theme 100%', (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '12_done_light_100',
        theme: SimpleTheme.lightTheme,
        overrides: [
          simpleStepProvider.overrideWith((ref) => SimpleStep.recover),
          restoreResultsProvider.overrideWith((ref) => {
            'recovered_count': 14,
            'repaired_count': 2,
            'failed_count': 0,
            'elapsed_seconds': 48,
            'destination_path': r'D:\Recovered\2026-11-21',
          }),
        ],
      );
    });

    testWidgets('13. Done Screen - Dark Theme 100%', (tester) async {
      await captureScreen(
        tester: tester,
        widget: const SimpleShell(),
        filename: '13_done_dark_100',
        theme: SimpleTheme.darkTheme,
        overrides: [
          simpleStepProvider.overrideWith((ref) => SimpleStep.recover),
          restoreResultsProvider.overrideWith((ref) => {
            'recovered_count': 14,
            'repaired_count': 2,
            'failed_count': 0,
            'elapsed_seconds': 48,
            'destination_path': r'D:\Recovered\2026-11-21',
          }),
        ],
      );
    });

    // ── STARTUP ERROR ─────────────────────────────────────────────────────────
    testWidgets('14. Startup Error State Screen', (tester) async {
      await captureScreen(
        tester: tester,
        widget: AegisSplashScreen(
          stage: StartupStage.failed,
          progress: 0.50,
          statusText: 'Connecting to the Aegis service...',
          errorMessage:
              'Could not connect to the Aegis service.\nPlease ensure the Aegis background service is running.',
          onRetry: () {},
        ),
        filename: '14_startup_error_state_100',
        theme: SimpleTheme.lightTheme,
      );
    });
  });
}
