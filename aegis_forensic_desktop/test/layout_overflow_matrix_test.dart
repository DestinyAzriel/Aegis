import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lucide_icons/lucide_icons.dart';

import 'package:aegis_forensic_desktop/models/simple_recovery_models.dart';
import 'package:aegis_forensic_desktop/providers/simple_recovery_providers.dart';
import 'package:aegis_forensic_desktop/views/simple/choose_location_view.dart';
import 'package:aegis_forensic_desktop/views/simple/done_view.dart';
// results_view.dart removed (merged into scanning_view.dart in v3)
import 'package:aegis_forensic_desktop/views/simple/scanning_view.dart';
import 'package:aegis_forensic_desktop/widgets/simple_shell.dart';
import 'package:aegis_forensic_desktop/widgets/splash_screen.dart';

void main() {
  const List<Size> testSizes = [
    Size(960, 600),
    Size(1024, 768),
    Size(1280, 720),
    Size(1366, 768),
    Size(1920, 1080),
    Size(2560, 1440),
  ];

  const List<double> textScales = [1.0, 1.5, 2.0];

  final Map<String, ThemeData> themes = {
    'light': SimpleTheme.lightTheme,
    'dark': SimpleTheme.darkTheme,
    'high-contrast': SimpleTheme.highContrastTheme,
  };

  // Synthetic large dataset with 120 items and long filenames/paths
  final List<RecoveredFileItem> largeDataset = List.generate(
    120,
    (i) => RecoveredFileItem(
      id: 'item_$i',
      displayName: 'EXTREMELY_LONG_FILENAME_RECOVERED_FORENSIC_ARTIFACT_${i.toString().padLeft(4, "0")}.JPEG',
      category: i % 2 == 0 ? 'photos' : (i % 3 == 0 ? 'documents' : 'videos'),
      sizeBytes: 1024 * 1024 * (i + 1),
      recoverability: i % 4 == 0
          ? RecoverabilityState.partial
          : (i % 5 == 0 ? RecoverabilityState.likelyErased : RecoverabilityState.intact),
      reason: 'All clusters intact',
      originalPath: r'D:\Very\Deep\Forensic\Carved\Directory\Structure\Path\Item_' '$i.bin',
    ),
  );

  group('Layout Robustness & Overflow Test Matrix', () {
    for (final size in testSizes) {
      for (final textScale in textScales) {
        testWidgets(
          'ChooseLocationView at ${size.width.toInt()}x${size.height.toInt()} with textScale=$textScale (no overflow, action bar visible)',
          (tester) async {
            tester.view.physicalSize = size;
            tester.view.devicePixelRatio = 1.0;
            addTearDown(tester.view.resetPhysicalSize);

            await tester.pumpWidget(
              ProviderScope(
                overrides: [
                  locationsProvider.overrideWith(
                    (ref) async => [
                      const LocationItem(
                        id: 'drive_c',
                        type: LocationType.drive,
                        displayName: 'Local Disk (C:)',
                        subtitle: '238 GB Â· 1.4 GB free',
                        sizeBytes: 256000000000,
                        freeBytes: 1400000000,
                        isSystem: true,
                      ),
                      const LocationItem(
                        id: 'drive_d',
                        type: LocationType.drive,
                        displayName: 'Data (D:)',
                        subtitle: '149 GB Â· 112 GB free',
                        sizeBytes: 160000000000,
                        freeBytes: 120000000000,
                      ),
                      const LocationItem(
                        id: 'recycle_bin',
                        type: LocationType.recycleBin,
                        displayName: 'Recycle Bin',
                        subtitle: 'Files you deleted on this computer',
                        sizeBytes: 0,
                        freeBytes: 0,
                      ),
                    ],
                  ),
                ],
                child: MaterialApp(
                  theme: SimpleTheme.lightTheme,
                  home: MediaQuery(
                    data: MediaQueryData(
                      size: size,
                      textScaler: TextScaler.linear(textScale),
                    ),
                    child: const Scaffold(body: ChooseLocationView()),
                  ),
                ),
              ),
            );

            await tester.pumpAndSettle();
            expect(tester.takeException(), isNull, reason: 'RenderFlex overflow detected!');

            // Verify the bottom action bar button is present and fully inside viewport
            final buttonFinder = find.widgetWithText(FilledButton, 'Choose where to look');
            expect(buttonFinder, findsOneWidget);

            final buttonRect = tester.getRect(buttonFinder);
            expect(buttonRect.bottom, lessThanOrEqualTo(size.height),
                reason: 'Choose where to look button is clipped past bottom of viewport!');
            expect(buttonRect.top, greaterThanOrEqualTo(0.0));
          },
        );

        testWidgets(
          'SimpleShell at ${size.width.toInt()}x${size.height.toInt()} with textScale=$textScale (separated stepper row no overflow)',
          (tester) async {
            tester.view.physicalSize = size;
            tester.view.devicePixelRatio = 1.0;
            addTearDown(tester.view.resetPhysicalSize);

            await tester.pumpWidget(
              ProviderScope(
                overrides: [
                  locationsProvider.overrideWith(
                    (ref) async => [
                      const LocationItem(
                        id: 'drive_e',
                        type: LocationType.drive,
                        displayName: 'SanDisk USB (E:)',
                        subtitle: '29.8 GB · removable',
                        sizeBytes: 30000000000,
                        freeBytes: 25000000000,
                        isRemovable: true,
                      ),
                      const LocationItem(
                        id: 'drive_c',
                        type: LocationType.drive,
                        displayName: 'Local Disk (C:)',
                        subtitle: '238 GB · 1.4 GB free',
                        sizeBytes: 256000000000,
                        freeBytes: 1400000000,
                        isSystem: true,
                        isSsd: true,
                        trimEnabled: true,
                      ),
                    ],
                  ),
                ],
                child: MaterialApp(
                  theme: SimpleTheme.lightTheme,
                  home: MediaQuery(
                    data: MediaQueryData(
                      size: size,
                      textScaler: TextScaler.linear(textScale),
                    ),
                    child: const Scaffold(body: SimpleShell()),
                  ),
                ),
              ),
            );

            await tester.pumpAndSettle();
            expect(tester.takeException(), isNull, reason: 'SimpleShell overflow at $size textScale=$textScale');
            expect(find.text('Choose'), findsOneWidget);
            if (size.width < 1000) {
              expect(find.text('Scan & review'), findsNothing);
              expect(find.text('2'), findsOneWidget);
              expect(find.text('3'), findsOneWidget);
            } else {
              expect(find.text('Scan & review'), findsOneWidget);
              expect(find.text('Recover'), findsOneWidget);
            }
          },
        );

        testWidgets(
          'ScanningView at ${size.width.toInt()}x${size.height.toInt()} with textScale=$textScale (no overflow, action bar visible)',
          (tester) async {
            tester.view.physicalSize = size;
            tester.view.devicePixelRatio = 1.0;
            addTearDown(tester.view.resetPhysicalSize);

            await tester.pumpWidget(
              ProviderScope(
                overrides: [
                  locationsProvider.overrideWith((ref) async => const []),
                  recoveryStatusProvider.overrideWith(
                    (ref) => const RecoveryStatus(
                      recoveryId: 'rec_test',
                      locationId: 'drive_c',
                      stage: 'deep_scan',
                      percent: 42.5,
                      bytesScanned: 10000000000,
                      totalBytes: 25000000000,
                      etaFormatted: 'About 4 minutes left',
                      filesFound: 342,
                      categoryCounts: {'photos': 200, 'documents': 100, 'videos': 42},
                    ),
                  ),
                ],
                child: MaterialApp(
                  theme: SimpleTheme.darkTheme,
                  home: MediaQuery(
                    data: MediaQueryData(
                      size: size,
                      textScaler: TextScaler.linear(textScale),
                    ),
                    child: const Scaffold(body: ScanningView()),
                  ),
                ),
              ),
            );

            await tester.pump();
            expect(tester.takeException(), isNull, reason: 'RenderFlex overflow detected in ScanningView!');

            final buttonFinder = find.widgetWithText(FilledButton, 'Recover selected');
            expect(buttonFinder, findsOneWidget);

            final buttonRect = tester.getRect(buttonFinder);
            expect(buttonRect.bottom, lessThanOrEqualTo(size.height),
                reason: 'ScanningView bottom action bar clipped!');
          },
        );

        testWidgets(
          'ScanningView with 120 items & preview at ${size.width.toInt()}x${size.height.toInt()} textScale=$textScale (no overflow)',
          (tester) async {
            tester.view.physicalSize = size;
            tester.view.devicePixelRatio = 1.0;
            addTearDown(tester.view.resetPhysicalSize);

            await tester.pumpWidget(
              ProviderScope(
                overrides: [
                  locationsProvider.overrideWith((ref) async => const []),
                  recoveryItemsProvider.overrideWith((ref) => largeDataset),
                  previewItemProvider.overrideWith((ref) => largeDataset.first),
                ],
                child: MaterialApp(
                  theme: SimpleTheme.highContrastTheme,
                  home: MediaQuery(
                    data: MediaQueryData(
                      size: size,
                      textScaler: TextScaler.linear(textScale),
                    ),
                    child: const Scaffold(body: ScanningView()),
                  ),
                ),
              ),
            );

            await tester.pumpAndSettle();
            expect(tester.takeException(), isNull, reason: 'RenderFlex overflow in ScanningView with large dataset!');

            final recoverBtn = find.widgetWithText(FilledButton, 'Recover selected');
            expect(recoverBtn, findsOneWidget);

            final rect = tester.getRect(recoverBtn);
            expect(rect.bottom, lessThanOrEqualTo(size.height),
                reason: 'Recover selected button clipped below viewport!');
          },
        );
      }
    }

    testWidgets('DoneView renders without clipping or overflow at minimum size 960x600', (tester) async {
      tester.view.physicalSize = const Size(960, 600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);

      await tester.pumpWidget(
        ProviderScope(
          child: MaterialApp(
            theme: SimpleTheme.lightTheme,
            home: const Scaffold(body: DoneView()),
          ),
        ),
      );

      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('AegisSplashScreen renders all stages without overflow at 960x600', (tester) async {
      tester.view.physicalSize = const Size(960, 600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);

      for (final stage in StartupStage.values) {
        await tester.pumpWidget(
          MaterialApp(
            home: AegisSplashScreen(
              stage: stage,
              progress: 0.65,
              statusText: 'Connecting to the Aegis service...',
              errorMessage: stage == StartupStage.failed ? 'Service unavailable' : null,
              onRetry: () {},
            ),
          ),
        );
        await tester.pump();
        expect(tester.takeException(), isNull);
      }
    });

    for (final entry in themes.entries) {
      testWidgets('ChooseLocationView in theme "${entry.key}" displays accessible low space badge', (tester) async {
        tester.view.physicalSize = const Size(1280, 800);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(tester.view.resetPhysicalSize);

        await tester.pumpWidget(
          ProviderScope(
            overrides: [
              locationsProvider.overrideWith(
                (ref) async => [
                  const LocationItem(
                    id: 'drive_c',
                    type: LocationType.drive,
                    displayName: 'Local Disk (C:)',
                    subtitle: '238 GB Â· 1.4 GB free',
                    sizeBytes: 256000000000,
                    freeBytes: 1400000000, // < 5GB
                    isSystem: true,
                  ),
                ],
              ),
            ],
            child: MaterialApp(
              theme: entry.value,
              home: const Scaffold(body: ChooseLocationView()),
            ),
          ),
        );

        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);

        // Assert accessible labelled warning badge is present (Defect 4 fix)
        expect(find.text('Low space'), findsOneWidget);
        expect(find.byIcon(LucideIcons.alertTriangle), findsOneWidget);
      });
    }

    testWidgets('ScanningView low-space destination warning does not overflow at 960x600', (tester) async {
      tester.view.physicalSize = const Size(960, 600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            locationsProvider.overrideWith(
              (ref) async => [
                const LocationItem(
                  id: 'drive_c',
                  type: LocationType.drive,
                  displayName: 'Local Disk (C:)',
                  subtitle: '238 GB · 1.4 GB free',
                  sizeBytes: 256000000000,
                  freeBytes: 1400000000,
                  isSystem: true,
                ),
              ],
            ),
            destinationPathProvider.overrideWith((ref) => r'C:\Recovered'),
            recoveryItemsProvider.overrideWith((ref) => largeDataset),
          ],
          child: MaterialApp(
            theme: SimpleTheme.lightTheme,
            home: const Scaffold(body: ScanningView()),
          ),
        ),
      );

      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(find.textContaining('Low space on this destination drive'), findsOneWidget);
    });
  });
}

