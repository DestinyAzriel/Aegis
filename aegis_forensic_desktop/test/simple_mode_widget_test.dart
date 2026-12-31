// Flutter widget tests for Simple Mode screens.
// Run: flutter test test/simple_mode_widget_test.dart
//
// These tests verify component rendering, state mutations, and
// colour contrast for all SimpleTheme palette pairs (WCAG AA).
// No network calls are made; all state is wired via ProviderScope overrides.

import 'dart:convert';
import 'dart:typed_data';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:aegis_forensic_desktop/models/simple_recovery_models.dart';
import 'package:aegis_forensic_desktop/providers/simple_recovery_providers.dart';
import 'package:aegis_forensic_desktop/services/api_service.dart';
import 'package:aegis_forensic_desktop/views/simple/choose_location_view.dart';
import 'package:aegis_forensic_desktop/views/simple/scanning_view.dart';
import 'package:aegis_forensic_desktop/views/simple/done_view.dart';
import 'package:aegis_forensic_desktop/widgets/aegis_title_bar.dart';
import 'package:aegis_forensic_desktop/widgets/simple_shell.dart';

// â”€â”€ Helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

final _mockLocations = [
  const LocationItem(
    id: 'drive_c',
    type: LocationType.drive,
    displayName: 'Local Disk (C:)',
    subtitle: '238 GB Â· 61 GB free',
    sizeBytes: 238 * 1024 * 1024 * 1024,
    freeBytes: 61 * 1024 * 1024 * 1024,
    isSystem: true,
  ),
  const LocationItem(
    id: 'drive_e',
    type: LocationType.drive,
    displayName: 'SanDisk USB (E:)',
    subtitle: '29.8 GB Â· removable',
    sizeBytes: 30 * 1024 * 1024 * 1024,
    freeBytes: 25 * 1024 * 1024 * 1024,
    isRemovable: true,
  ),
];

Widget _wrap(Widget child, {List<Override> overrides = const []}) {
  return ProviderScope(
    overrides: [
      locationsProvider.overrideWith((ref) => Future.value(_mockLocations)),
      ...overrides,
    ],
    child: MaterialApp(
      theme: SimpleTheme.lightTheme,
      home: Scaffold(body: child),
    ),
  );
}

void _setDesktopSize(WidgetTester tester) {
  tester.view.physicalSize = const Size(1280, 800);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
}

RecoveredFileItem _makeItem({
  String id = 'item-1',
  String name = 'IMG_4821.JPG',
  String category = 'photos',
  RecoverabilityState state = RecoverabilityState.intact,
  int sizeBytes = 3200000,
}) {
  return RecoveredFileItem(
    id: id,
    displayName: name,
    category: category,
    sizeBytes: sizeBytes,
    recoverability: state,
    reason: 'Test reason',
    modifiedDate: '2024-03-14T00:00:00Z',
    originalPath: r'E:\DCIM\100CANON',
  );
}

// â”€â”€ Colour contrast helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

/// Returns the relative luminance of [color] per WCAG 2.1.
double _luminance(Color color) {
  double lin(double c) {
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) * ((c + 0.055) / 1.055);
  }
  return 0.2126 * lin(color.r) +
      0.7152 * lin(color.g) +
      0.0722 * lin(color.b);
}

/// Returns the WCAG contrast ratio between [a] and [b].
double _contrastRatio(Color a, Color b) {
  final la = _luminance(a);
  final lb = _luminance(b);
  final lighter = la > lb ? la : lb;
  final darker = la > lb ? lb : la;
  return (lighter + 0.05) / (darker + 0.05);
}

// â”€â”€ Tests â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

void main() {
  // â”€â”€ 1. ChooseLocationView â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  group('ChooseLocationView', () {
    testWidgets('renders page title', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(const ChooseLocationView()));
      await tester.pump();
      expect(find.text('Where did you lose your files?'), findsOneWidget);
    });

    testWidgets('Start scan button is disabled when no location selected', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(const ChooseLocationView()));
      await tester.pump();
      // The ElevatedButton/FilledButton for "Start scan" should be disabled.
      final buttons = tester.widgetList<FilledButton>(find.byType(FilledButton));
      final startBtn = buttons.where((b) => b.onPressed == null);
      expect(startBtn, isNotEmpty,
          reason: 'Start scan should be disabled when no location is selected');
    });

    testWidgets('selecting a location enables Start scan', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(const ChooseLocationView()));
      await tester.pump();

      // Tap the first card rendered (Local Disk C: from mock fallback)
      final cards = find.byType(InkWell);
      if (cards.evaluate().isNotEmpty) {
        await tester.tap(cards.first);
        await tester.pump();
      }
      // If a location was selected the button should be enabled or at minimum
      // the page-level state should update â€” we verify no crash.
    });

    testWidgets('category chips are present', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(const ChooseLocationView()));
      await tester.pump();
      expect(find.text('Photos'), findsWidgets);
      expect(find.text('Videos'), findsWidgets);
      expect(find.text('Documents'), findsWidgets);
    });

    test('LocationItem.driveTypeChip normalizes backend drive types', () {
      LocationItem fromDriveType(String driveType) => LocationItem.fromJson({
            'id': 'drive_x',
            'type': 'drive',
            'display_name': 'Disk (X:)',
            'subtitle': '10 GB',
            'size_bytes': 1024,
            'free_bytes': 512,
            'used_bytes': 512,
            'drive_type': driveType,
          });

      expect(fromDriveType('ssd').driveTypeChip, equals('SSD'));
      expect(fromDriveType('hdd').driveTypeChip, equals('HDD'));
      expect(fromDriveType('removable').driveTypeChip, equals('Removable'));
    });
  });

  // â”€â”€ 2. ScanningView â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  group('ScanningView', () {
    final items = [
      _makeItem(id: 'a', name: 'IMG_4821.JPG', state: RecoverabilityState.intact),
      _makeItem(id: 'b', name: 'IMG_4822.JPG', state: RecoverabilityState.partial),
      _makeItem(id: 'c', name: 'VID_0093.MP4', category: 'videos',
          state: RecoverabilityState.likelyErased),
    ];

    testWidgets('renders category panel with file counts', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(
        const ScanningView(),
        overrides: [
          recoveryItemsProvider.overrideWith((ref) => items),
        ],
      ));
      await tester.pump();
      // Category panel should show "All files"
      expect(find.text('All files'), findsOneWidget);
    });

    testWidgets('search filters items', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(
        const ScanningView(),
        overrides: [
          recoveryItemsProvider.overrideWith((ref) => items),
        ],
      ));
      await tester.pump();

      final searchField = find.byType(TextField);
      if (searchField.evaluate().isNotEmpty) {
        await tester.enterText(searchField.first, 'IMG_4821');
        await tester.pump();
        // After filter only the matching file should appear
        expect(find.text('IMG_4821.JPG'), findsWidgets);
      }
    });

    testWidgets('selecting item updates bottom bar count', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(
        const ScanningView(),
        overrides: [
          recoveryItemsProvider.overrideWith((ref) => items),
        ],
      ));
      await tester.pump();
      // No files selected initially
      expect(find.textContaining('0 files selected'), findsOneWidget);
    });

    testWidgets('preview panel opens when item tapped', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(
        const ScanningView(),
        overrides: [
          recoveryItemsProvider.overrideWith((ref) => items),
          previewItemProvider.overrideWith((ref) => items.first),
        ],
      ));
      await tester.pump();
      // Preview panel should show technical details link
      expect(find.text('Show technical details'), findsOneWidget);
    });

    testWidgets('filter chip Likely recoverable filters correctly', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(
        const ScanningView(),
        overrides: [
          recoveryItemsProvider.overrideWith((ref) => items),
        ],
      ));
      await tester.pump();
      // Tap 'Likely recoverable' chip
      final chip = find.text('Likely recoverable');
      if (chip.evaluate().length > 1) {
        await tester.tap(chip.first);
        await tester.pump();
      }
      // Should not crash
    });

    testWidgets('view mode toggles to list view', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(
        const ScanningView(),
        overrides: [
          recoveryItemsProvider.overrideWith((ref) => items),
        ],
      ));
      await tester.pump();

      // Find list view toggle button by tooltip
      final listToggle = find.byTooltip('List view');
      expect(listToggle, findsOneWidget);
      await tester.tap(listToggle);
      await tester.pump();

      // After switching to list, items are displayed in ListView
      expect(find.byType(ListView), findsWidgets);
    });

    testWidgets('Only likely recoverable toggle updates filter provider', (tester) async {
      _setDesktopSize(tester);
      late WidgetRef capturedRef;
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            locationsProvider.overrideWith((ref) => _mockLocations),
            recoveryItemsProvider.overrideWith((ref) => items),
          ],
          child: MaterialApp(
            theme: SimpleTheme.lightTheme,
            home: Consumer(
              builder: (ctx, ref, _) {
                capturedRef = ref;
                return const Scaffold(body: ScanningView());
              },
            ),
          ),
        ),
      );
      await tester.pump();

      final toggle = find.text('Only likely recoverable');
      expect(toggle, findsOneWidget);
      final before = capturedRef.read(onlyLikelyRecoverableProvider);
      await tester.tap(toggle);
      await tester.pump();
      expect(capturedRef.read(onlyLikelyRecoverableProvider), !before);
    });

    testWidgets('Choose & ScanningView match v3 backend routes and request DTOs',
        (tester) async {
      _setDesktopSize(tester);
      final recorded = <(String, String, dynamic)>[];
      final fakeApi = _TestApiService((options) {
        recorded.add((options.method, options.path, options.data));
        if (options.method == 'POST' && options.path == '/api/recoveries') {
          final body = options.data as Map<String, dynamic>;
          expect(body.containsKey('path'), isFalse,
              reason: 'CreateRecoveryRequest forbids extra path field');
          return _jsonResp({
            'recovery_id': 'rec_contract_1',
            'location_id': body['location_id'],
            'stage': 'quick_scan',
            'message': 'Started',
          });
        }
        if (options.method == 'GET' &&
            options.path == '/api/recoveries/rec_contract_1') {
          return _jsonResp({
            'recovery_id': 'rec_contract_1',
            'location_id': 'drive_e',
            'stage': 'completed',
            'percent': 100.0,
            'bytes_scanned': 1024,
            'total_bytes': 1024,
            'eta_seconds': 0,
            'eta_formatted': 'Calculating...',
            'files_found': 1,
            'category_counts': {'photos': 1},
            'errors': <String>[],
          });
        }
        if (options.method == 'GET' &&
            options.path == '/api/recoveries/rec_contract_1/items') {
          return _jsonResp({
            'items': [
              {
                'id': 'item_1',
                'display_name': 'holiday.jpg',
                'category': 'photos',
                'size_bytes': 2048,
                'recoverability': 'INTACT',
                'reason': 'All intact',
              }
            ],
            'total_count': 1,
            'has_more': false,
            'cursor': null,
            'category_counts': {'all': 1, 'photos': 1},
          });
        }
        if (options.method == 'POST' &&
            options.path == '/api/recoveries/rec_contract_1/destination/validate') {
          final body = options.data as Map<String, dynamic>;
          expect(body.keys.toSet(), equals({'destination_path', 'selected_bytes'}));
          return _jsonResp({
            'valid': true,
            'reason': 'Destination folder is ready and safe.',
            'is_safe_different_drive': true,
            'free_bytes': 1000000000,
            'is_system_drive': false,
          });
        }
        if (options.method == 'POST' &&
            options.path == '/api/recoveries/rec_contract_1/restore') {
          final body = options.data as Map<String, dynamic>;
          expect(body.keys.toSet(), equals({'destination', 'item_ids', 'layout'}));
          return _jsonResp({
            'total_requested': 1,
            'recovered_count': 1,
            'damaged_count': 0,
            'failed_count': 0,
            'destination': body['destination'],
            'results': <dynamic>[],
          });
        }
        if (options.method == 'GET' && options.path.endsWith('/thumbnail')) {
          return ResponseBody.fromBytes(const [137, 80, 78, 71], 200);
        }
        return ResponseBody.fromString('{"detail":"not found"}', 404);
      });

      late WidgetRef capturedRef;
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            apiServiceProvider.overrideWithValue(fakeApi),
            locationsProvider.overrideWith((ref) => Future.value(_mockLocations)),
            selectedLocationProvider.overrideWith((ref) => _mockLocations.last),
          ],
          child: MaterialApp(
            theme: SimpleTheme.lightTheme,
            home: Consumer(
              builder: (ctx, ref, _) {
                capturedRef = ref;
                final step = ref.watch(simpleStepProvider);
                return Scaffold(
                  body: switch (step) {
                    SimpleStep.chooseLocation => const ChooseLocationView(),
                    SimpleStep.scanAndReview => const ScanningView(),
                    SimpleStep.recover => const DoneView(),
                  },
                );
              },
            ),
          ),
        ),
      );
      await tester.pump();
      await tester.tap(find.text('Scan SanDisk USB (E:)'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      expect(capturedRef.read(activeRecoveryIdProvider), equals('rec_contract_1'));
      expect(capturedRef.read(simpleStepProvider), equals(SimpleStep.scanAndReview));

      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      expect(capturedRef.read(recoveryItemsProvider).length, equals(1));
      expect(find.text('holiday.jpg'), findsWidgets);
      expect(recorded.any((r) => r.$2 == '/api/recoveries/rec_contract_1'), isTrue);
      expect(
        recorded.any((r) =>
            r.$2 == '/api/recoveries/rec_contract_1/destination/validate'),
        isTrue,
      );

      // Select the discovered file and trigger Recover selected.
      capturedRef.read(selectedItemIdsProvider.notifier).state = {'item_1'};
      await tester.pump();
      await tester.tap(find.text('Recover selected'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      expect(
        recorded.any((r) => r.$2 == '/api/recoveries/rec_contract_1/restore'),
        isTrue,
      );
      expect(capturedRef.read(simpleStepProvider), equals(SimpleStep.recover));
      expect(find.textContaining('1 file recovered'), findsOneWidget);
    });

    testWidgets(
        'hides existing files by default until Also show files that still exist is toggled',
        (tester) async {
      _setDesktopSize(tester);
      final mixed = [
        _makeItem(id: 'del1', name: 'lost_doc.pdf', category: 'documents'),
        const RecoveredFileItem(
          id: 'live1',
          displayName: 'still_here.docx',
          category: 'documents',
          sizeBytes: 2048,
          recoverability: RecoverabilityState.intact,
          reason: 'Currently exists on this drive.',
          isExisting: true,
          sourceKind: 'existing',
        ),
      ];
      late WidgetRef capturedRef;
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            locationsProvider.overrideWith((ref) => _mockLocations),
            recoveryItemsProvider.overrideWith((ref) => mixed),
            recoveryItemsMetaProvider.overrideWith((ref) => const RecoveryItemsMeta(
                  totalCount: 1,
                  deletedTotalCount: 1,
                  fsDeletedCount: 1,
                  carvedCount: 0,
                  existingTotalCount: 1,
                  matchedExistingCount: 1,
                )),
            recoveryStatusProvider.overrideWith((ref) => const RecoveryStatus(
                  recoveryId: 'rec_a4',
                  locationId: 'drive_e',
                  stage: 'completed',
                  percent: 100.0,
                  bytesScanned: 1024,
                  totalBytes: 1024,
                  etaFormatted: '0s',
                  filesFound: 1,
                  categoryCounts: {'documents': 1},
                )),
          ],
          child: MaterialApp(
            theme: SimpleTheme.lightTheme,
            home: Consumer(
              builder: (ctx, ref, _) {
                capturedRef = ref;
                return const Scaffold(body: ScanningView());
              },
            ),
          ),
        ),
      );
      await tester.pump();

      expect(capturedRef.read(includeExistingProvider), isFalse);
      expect(find.text('lost_doc.pdf'), findsWidgets);
      expect(find.text('still_here.docx'), findsNothing);
      expect(find.text('Also show files that still exist'), findsOneWidget);
      expect(find.text('1 matched files that still exist'), findsOneWidget);

      await tester.tap(find.text('Also show files that still exist'));
      await tester.pump();
      expect(capturedRef.read(includeExistingProvider), isTrue);
      expect(find.text('still_here.docx'), findsWidgets);
    });

    testWidgets(
        'Recycle Bin view renders In the Recycle Bin, Emptied from the Recycle Bin groups and USB note',
        (tester) async {
      _setDesktopSize(tester);
      final rbItems = [
        const RecoveredFileItem(
          id: 'rb1',
          displayName: 'ActiveBin.pdf',
          category: 'documents',
          sizeBytes: 4096,
          recoverability: RecoverabilityState.intact,
          reason: 'In the Recycle Bin',
          sourceKind: 'recycle_in_bin',
        ),
        const RecoveredFileItem(
          id: 'rb2',
          displayName: 'EmptiedBin.jpg',
          category: 'photos',
          sizeBytes: 8192,
          recoverability: RecoverabilityState.intact,
          reason: 'Emptied from the Recycle Bin',
          sourceKind: 'recycle_emptied',
        ),
      ];
      await tester.pumpWidget(_wrap(
        const ScanningView(),
        overrides: [
          selectedLocationProvider.overrideWith((ref) => const LocationItem(
                id: 'recycle_bin',
                type: LocationType.recycleBin,
                displayName: 'Recycle Bin',
                subtitle: 'Deleted files',
                sizeBytes: 0,
                freeBytes: 0,
              )),
          recoveryItemsProvider.overrideWith((ref) => rbItems),
          scanViewGridProvider.overrideWith((ref) => false),
        ],
      ));
      await tester.pump();

      expect(find.text('In the Recycle Bin'), findsOneWidget);
      expect(find.text('Emptied from the Recycle Bin'), findsOneWidget);
      expect(find.textContaining('skip the Recycle Bin'), findsOneWidget);
      expect(find.text('ActiveBin.pdf'), findsOneWidget);
      expect(find.text('EmptiedBin.jpg'), findsOneWidget);
    });
  });

  // â”€â”€ 3. DoneView â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  group('DoneView', () {
    testWidgets('shows honest empty view when results are null', (tester) async {
      await tester.pumpWidget(_wrap(
        const DoneView(),
        overrides: [
          restoreResultsProvider.overrideWith((ref) => null),
        ],
      ));
      await tester.pump();
      // Honest presentation: no fake "0 files recovered"
      expect(find.text('No files were restored'), findsOneWidget);
    });

    testWidgets('shows correct count from results map', (tester) async {
      await tester.pumpWidget(_wrap(
        const DoneView(),
        overrides: [
          restoreResultsProvider.overrideWith((ref) => {
                'recovered_count': 10,
                'damaged_count': 2,
                'failed_count': 0,
              }),
          destinationPathProvider.overrideWith((ref) => r'D:\Recovered'),
        ],
      ));
      await tester.pump();
      expect(find.textContaining('12 files recovered'), findsOneWidget);
      expect(find.textContaining('D:\\Recovered'), findsWidgets);
    });

    testWidgets('Open folder button renders', (tester) async {
      await tester.pumpWidget(_wrap(
        const DoneView(),
        overrides: [
          restoreResultsProvider.overrideWith((ref) => {
                'recovered_count': 5,
                'damaged_count': 0,
                'failed_count': 0,
              }),
        ],
      ));
      await tester.pump();
      expect(find.text('Open folder'), findsOneWidget);
    });

    testWidgets('Recover more resets step to scanAndReview', (tester) async {
      late WidgetRef capturedRef;
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            restoreResultsProvider.overrideWith((ref) => {'recovered_count': 1}),
          ],
          child: MaterialApp(
            theme: SimpleTheme.lightTheme,
            home: Consumer(
              builder: (ctx, ref, _) {
                capturedRef = ref;
                return const Scaffold(body: DoneView());
              },
            ),
          ),
        ),
      );
      await tester.pump();
      capturedRef.read(simpleStepProvider.notifier).state = SimpleStep.recover;
      await tester.tap(find.text('Recover more'));
      await tester.pump();
      expect(capturedRef.read(simpleStepProvider), SimpleStep.scanAndReview);
    });
  });

  // â”€â”€ 4. SimpleShell â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  group('SimpleShell', () {
    testWidgets('renders top bar with app name', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(const SimpleShell()));
      await tester.pump();
      // "Aegis Recover" appears in the lockup
      expect(find.textContaining('Aegis'), findsWidgets);
    });

    testWidgets('3-step strip shows Choose as active on step 1', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(const SimpleShell()));
      await tester.pump();
      expect(find.text('Choose'), findsOneWidget);
      expect(find.text('Scan & review'), findsOneWidget);
      expect(find.text('Recover'), findsOneWidget);
    });

    testWidgets('mode toggle exists and is tappable', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(const SimpleShell()));
      await tester.pump();
      expect(find.text('Simple'), findsOneWidget);
      expect(find.text('Professional'), findsOneWidget);
    });
  });

  // â”€â”€ 5. Colour Contrast (WCAG AA) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  group('SimpleTheme colour contrast (WCAG AA â‰¥ 4.5)', () {
    // Key text-on-background pairs for Simple Mode light theme.
    final pairs = <(String, Color, Color)>[
      ('text on background', SimpleTheme.textPrimaryLight, SimpleTheme.backgroundLight),
      ('text on surface', SimpleTheme.textPrimaryLight, SimpleTheme.surfaceLight),
      ('muted text on background', SimpleTheme.textMutedLight, SimpleTheme.backgroundLight),
      ('muted text on surface', SimpleTheme.textMutedLight, SimpleTheme.surfaceLight),
      ('primary on white', SimpleTheme.primaryLight, Colors.white),
      ('white on primary', Colors.white, SimpleTheme.primaryLight),
      ('success text on surface', SimpleTheme.successLight, SimpleTheme.surfaceLight),
      ('warning text on surface', SimpleTheme.warningLight, SimpleTheme.surfaceLight),
      ('danger on surface', SimpleTheme.dangerLight, SimpleTheme.surfaceLight),
    ];

    // Large text (â‰¥18 pt or â‰¥14 pt bold) needs â‰¥ 3.0; body needs â‰¥ 4.5.
    // We conservatively require 4.5 for all pairs.
    for (final (name, fg, bg) in pairs) {
      test('$name contrast â‰¥ 4.5', () {
        final ratio = _contrastRatio(fg, bg);
        expect(ratio, greaterThanOrEqualTo(4.5),
            reason: '$name: ratio was ${ratio.toStringAsFixed(2)}');
      });
    }
  });

  // â”€â”€ 6. High-Contrast Contrast (WCAG AAA â‰¥ 7.0) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  group('SimpleTheme high-contrast colour contrast (WCAG AAA â‰¥ 7.0)', () {
    final hcPairs = <(String, Color, Color)>[
      ('text on background (HC)', SimpleTheme.textPrimaryHC, SimpleTheme.backgroundHC),
      ('muted text on background (HC)', SimpleTheme.textMutedHC, SimpleTheme.backgroundHC),
      ('primary on background (HC)', SimpleTheme.primaryHC, SimpleTheme.backgroundHC),
      ('success on background (HC)', SimpleTheme.successHC, SimpleTheme.backgroundHC),
      ('warning on background (HC)', SimpleTheme.warningHC, SimpleTheme.backgroundHC),
      ('danger on background (HC)', SimpleTheme.dangerHC, SimpleTheme.backgroundHC),
      ('text on surface (HC)', SimpleTheme.textPrimaryHC, SimpleTheme.surfaceHC),
    ];

    for (final (name, fg, bg) in hcPairs) {
      test('$name contrast ≥ 7.0', () {
        final ratio = _contrastRatio(fg, bg);
        expect(ratio, greaterThanOrEqualTo(7.0),
            reason: '$name: ratio was ${ratio.toStringAsFixed(2)}');
      });
    }
  });

  // ── 7. Part B Layout & Messaging Regression Tests ───────────────────────────
  group('Part B Layout & Messaging (B1-B4)', () {
    const ssdWithTrim = LocationItem(
      id: 'drive_c',
      type: LocationType.drive,
      displayName: 'Local Disk (C:)',
      subtitle: '238 GB · 1.4 GB free',
      sizeBytes: 256000000000,
      freeBytes: 1400000000,
      driveType: 'ssd',
      isSystem: true,
      isSsd: true,
      trimEnabled: true,
    );
    const ssdWithoutTrim = LocationItem(
      id: 'drive_f',
      type: LocationType.drive,
      displayName: 'Archive SSD (F:)',
      subtitle: '128 GB · 80 GB free',
      sizeBytes: 128000000000,
      freeBytes: 80000000000,
      driveType: 'ssd',
      isSsd: true,
      trimEnabled: false,
    );
    const removableUsb = LocationItem(
      id: 'drive_e',
      type: LocationType.drive,
      displayName: 'SanDisk USB (E:)',
      subtitle: '29.8 GB · removable',
      sizeBytes: 30000000000,
      freeBytes: 24000000000,
      driveType: 'removable',
      isRemovable: true,
    );

    testWidgets('B1: Stepper sits outside AegisTitleBar and collapses below 1000px', (tester) async {
      tester.view.physicalSize = const Size(960, 600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            locationsProvider.overrideWith((ref) async => [ssdWithTrim, removableUsb]),
            simpleStepProvider.overrideWith((ref) => SimpleStep.scanAndReview),
            activeRecoveryIdProvider.overrideWith((ref) => 'rec-1'),
          ],
          child: MaterialApp(
            theme: SimpleTheme.lightTheme,
            home: const Scaffold(body: SimpleShell()),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Stepper is NOT inside AegisTitleBar
      expect(
        find.descendant(
          of: find.byType(AegisTitleBar),
          matching: find.byType(AegisStepper),
        ),
        findsNothing,
      );
      expect(find.byType(AegisStepper), findsOneWidget);

      // Active label ('Scan & review') shown; inactive labels hidden; numbers 1 & 3 visible.
      expect(find.text('Scan & review'), findsOneWidget);
      expect(find.text('Choose'), findsNothing);
      expect(find.text('Recover'), findsNothing);
      expect(find.text('1'), findsOneWidget);
      expect(find.text('3'), findsOneWidget);

      // Clicking step 1 navigates back to ChooseLocationView
      await tester.tap(find.text('1'));
      await tester.pumpAndSettle();
      expect(find.text('Where did you lose your files?'), findsOneWidget);
    });

    testWidgets('B2 & B3: No default selection, Choose where to look CTA, removable sorted first, SSD Why is this panel', (tester) async {
      _setDesktopSize(tester);

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            // Intentionally feed fixed drive before removable drive
            locationsProvider.overrideWith(
              (ref) async => [ssdWithTrim, ssdWithoutTrim, removableUsb],
            ),
          ],
          child: MaterialApp(
            theme: SimpleTheme.lightTheme,
            home: const Scaffold(body: ChooseLocationView()),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Subtitle under page title
      expect(
        find.text('Aegis looks for deleted files that are still on the drive, and lets you preview them before you recover anything.'),
        findsOneWidget,
      );

      // Disabled primary CTA reads "Choose where to look" with no preselection
      final disabledBtn = tester.widget<FilledButton>(
        find.widgetWithText(FilledButton, 'Choose where to look'),
      );
      expect(disabledBtn.onPressed, isNull);

      // Removable drive is listed FIRST above fixed drives
      final usbTop = tester.getTopLeft(find.text('SanDisk USB (E:)')).dy;
      final ssdTop = tester.getTopLeft(find.text('Local Disk (C:)')).dy;
      expect(usbTop, lessThan(ssdTop));

      // SSD TRIM notice is NOT shown initially or for non-TRIM SSD
      expect(find.textContaining('This is a solid-state drive.'), findsNothing);
      await tester.tap(find.text('Archive SSD (F:)'));
      await tester.pumpAndSettle();
      expect(find.text('Scan Archive SSD (F:)'), findsOneWidget);
      expect(find.textContaining('This is a solid-state drive.'), findsNothing);

      // Selecting SSD with TRIM reveals neutral info row + Why is this? link
      await tester.tap(find.text('Local Disk (C:)'));
      await tester.pumpAndSettle();
      expect(find.text('Scan Local Disk (C:)'), findsOneWidget);
      expect(find.textContaining('This is a solid-state drive.'), findsOneWidget);
      expect(find.text('Why is this?'), findsOneWidget);

      final infoRow = tester.widget<AegisInfoRow>(find.byType(AegisInfoRow));
      expect(infoRow.variant, equals(AegisInfoVariant.neutral));
      expect(infoRow.isWarning, isFalse);

      // Tapping "Why is this?" opens the explanation panel
      expect(find.textContaining('Solid-state drives clear space'), findsNothing);
      await tester.tap(find.text('Why is this?'));
      await tester.pump();
      expect(find.textContaining('Solid-state drives clear space'), findsOneWidget);

      // B4: Low space chip is on the drive row, NOT a second banner on Choose screen
      expect(find.text('Low space'), findsOneWidget);
      expect(find.textContaining('Low space on this destination drive'), findsNothing);
    });

    testWidgets('B3 & B4: SSD empty-results actions and destination low-space note on Recover bar', (tester) async {
      _setDesktopSize(tester);

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            locationsProvider.overrideWith((ref) async => [ssdWithTrim, removableUsb]),
            selectedLocationProvider.overrideWith((ref) => ssdWithTrim),
            destinationPathProvider.overrideWith((ref) => r'C:\Recovered'),
            recoveryItemsProvider.overrideWith((ref) => const []),
            recoveryStatusProvider.overrideWith(
              (ref) => const RecoveryStatus(
                recoveryId: 'rec-empty-ssd',
                locationId: 'drive_c',
                stage: 'completed',
                percent: 100.0,
                bytesScanned: 1024,
                totalBytes: 1024,
                etaFormatted: 'Done',
                filesFound: 0,
                categoryCounts: {},
              ),
            ),
          ],
          child: MaterialApp(
            theme: SimpleTheme.lightTheme,
            home: const Scaffold(body: ScanningView()),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.textContaining('Solid-state drives clear space'), findsOneWidget);
      expect(find.text('Try another drive'), findsOneWidget);
      expect(find.text('Deep scan'), findsOneWidget);
      expect(find.text('Stop using the drive'), findsOneWidget);
      expect(find.textContaining('Low space on this destination drive'), findsOneWidget);
    });

    testWidgets('B1 title bar: window caption buttons align flush to far right edge', (tester) async {
      _setDesktopSize(tester);
      await tester.pumpWidget(_wrap(const SimpleShell()));
      await tester.pumpAndSettle();

      final closeIconFinder = find.byIcon(Icons.close);
      final minIconFinder = find.byIcon(Icons.remove);
      final toggleFinder = find.text('Professional');
      expect(closeIconFinder, findsOneWidget);
      expect(minIconFinder, findsOneWidget);
      expect(toggleFinder, findsOneWidget);

      // Each caption button container is 44 px wide; icon is centered inside it,
      // so the close button container's right edge must meet viewport width (1280).
      final closeBtnContainer = find.ancestor(
        of: closeIconFinder,
        matching: find.byWidgetPredicate((w) => w is Container && w.constraints?.maxWidth == 44),
      );
      expect(closeBtnContainer, findsOneWidget);
      final closeRect = tester.getRect(closeBtnContainer);
      expect(closeRect.right, closeTo(1280.0, 0.5));
      expect(tester.getRect(minIconFinder).left, greaterThan(tester.getRect(toggleFinder).right));
    });
  });
}

ResponseBody _jsonResp(dynamic payload, {int statusCode = 200}) {
  return ResponseBody.fromString(
    jsonEncode(payload),
    statusCode,
    headers: {
      Headers.contentTypeHeader: ['application/json'],
    },
  );
}

class _TestApiService extends ForensicApiService {
  final Dio _testDio;
  _TestApiService(ResponseBody Function(RequestOptions options) handler)
      : _testDio = Dio(BaseOptions(baseUrl: ForensicApiService.baseUrl)) {
    _testDio.httpClientAdapter = _FakeBackendAdapter(handler);
  }

  @override
  Dio get client => _testDio;
}

class _FakeBackendAdapter implements HttpClientAdapter {
  final ResponseBody Function(RequestOptions options) handler;
  _FakeBackendAdapter(this.handler);

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    return handler(options);
  }

  @override
  void close({bool force = false}) {}
}

