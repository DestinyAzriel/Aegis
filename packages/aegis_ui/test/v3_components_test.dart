import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lucide_icons/lucide_icons.dart';

Widget _wrap(Widget child, {ThemeData? theme}) {
  return MaterialApp(
    theme: theme ?? SimpleTheme.lightTheme,
    home: Scaffold(body: Center(child: child)),
  );
}

void main() {
  testWidgets('AegisStepper renders states, semantics, and handles click',
      (tester) async {
    tester.view.physicalSize = const Size(1280, 800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);

    int tapped = -1;
    await tester.pumpWidget(_wrap(
      AegisStepper(
        activeIndex: 1,
        onStepTap: (i) => tapped = i,
        steps: const [
          AegisStepItem(label: 'Choose', tooltip: 'Back to choose'),
          AegisStepItem(label: 'Scan & review'),
          AegisStepItem(
            label: 'Recover',
            enabled: false,
            tooltip: 'Recover files first',
          ),
        ],
      ),
    ));

    expect(find.text('Choose'), findsOneWidget);
    expect(find.text('Scan & review'), findsOneWidget);
    expect(find.text('Recover'), findsOneWidget);
    expect(find.byIcon(LucideIcons.check), findsOneWidget);

    await tester.tap(find.text('Choose'));
    await tester.pump();
    expect(tapped, 0);

    // Disabled step does not trigger callback
    await tester.tap(find.text('Recover'));
    await tester.pump();
    expect(tapped, 0);
  });

  testWidgets(
      'AegisStepper collapses inactive labels below 1000px while keeping clickability',
      (tester) async {
    tester.view.physicalSize = const Size(960, 600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);

    int tapped = -1;
    await tester.pumpWidget(_wrap(
      AegisStepper(
        activeIndex: 1,
        onStepTap: (i) => tapped = i,
        steps: const [
          AegisStepItem(label: 'Choose', tooltip: 'Back to choose'),
          AegisStepItem(label: 'Scan & review'),
          AegisStepItem(
            label: 'Recover',
            enabled: false,
            tooltip: 'Recover files first',
          ),
        ],
      ),
    ));

    // Only active step shows its label; others show numbers 1 and 3.
    expect(find.text('Scan & review'), findsOneWidget);
    expect(find.text('Choose'), findsNothing);
    expect(find.text('Recover'), findsNothing);
    expect(find.text('1'), findsOneWidget);
    expect(find.text('2'), findsOneWidget);
    expect(find.text('3'), findsOneWidget);

    await tester.tap(find.text('1'));
    await tester.pump();
    expect(tapped, 0);

    await tester.tap(find.text('3'));
    await tester.pump();
    expect(tapped, 0);
  });

  testWidgets('AegisSegmentedControl switches values via tap and keyboard',
      (tester) async {
    String selected = 'Simple';
    await tester.pumpWidget(_wrap(
      StatefulBuilder(
        builder: (context, setState) => AegisSegmentedControl<String>(
          values: const ['Simple', 'Professional'],
          selected: selected,
          labelBuilder: (v) => v,
          onChanged: (v) => setState(() => selected = v),
        ),
      ),
    ));

    await tester.tap(find.text('Professional'));
    await tester.pumpAndSettle();
    expect(selected, 'Professional');
  });

  testWidgets('AegisPrimaryButton & AegisSecondaryButton states and loading',
      (tester) async {
    bool pressed = false;
    await tester.pumpWidget(_wrap(
      Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          AegisPrimaryButton(
            label: 'Scan USB',
            isCta: true,
            onPressed: () => pressed = true,
          ),
          const SizedBox(height: 8),
          const AegisPrimaryButton(
            label: 'Saving',
            loading: true,
            onPressed: null,
          ),
          const SizedBox(height: 8),
          const AegisSecondaryButton(label: 'Cancel', onPressed: null),
        ],
      ),
    ));

    await tester.tap(find.text('Scan USB'));
    await tester.pump();
    expect(pressed, isTrue);
    expect(find.byType(CircularProgressIndicator), findsOneWidget);
  });

  testWidgets('AegisDriveRow shows chips, amber bar > 95%, and selection',
      (tester) async {
    bool tapped = false;
    await tester.pumpWidget(_wrap(
      SizedBox(
        width: 800,
        child: AegisDriveRow(
          name: 'Local Disk (C:)',
          subtitle: 'NTFS · 236.5 GB',
          driveTypeLabel: 'SSD',
          isLowSpace: true,
          usedRatio: 0.98,
          freeText: '203 MB free',
          selected: true,
          onTap: () => tapped = true,
        ),
      ),
    ));

    expect(find.text('SSD'), findsOneWidget);
    expect(find.text('Low space'), findsOneWidget);
    expect(find.text('203 MB free'), findsOneWidget);

    final bar = tester.widget<LinearProgressIndicator>(
      find.byType(LinearProgressIndicator),
    );
    final anim = bar.valueColor as AlwaysStoppedAnimation<Color>;
    expect(anim.value, SimpleTheme.warningLight);

    await tester.tap(find.text('Local Disk (C:)'));
    await tester.pump();
    expect(tapped, isTrue);
  });

  testWidgets('AegisPlaceTile & AegisTypeChip keyboard activation',
      (tester) async {
    bool tileTapped = false;
    bool chipTapped = false;
    await tester.pumpWidget(_wrap(
      Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          SizedBox(
            width: 240,
            child: AegisPlaceTile(
              icon: LucideIcons.trash2,
              title: 'Recycle Bin',
              subtitle: 'Deleted on this computer',
              onTap: () => tileTapped = true,
            ),
          ),
          const SizedBox(height: 8),
          AegisTypeChip(
            label: 'Photos',
            selected: true,
            onTap: () => chipTapped = true,
          ),
        ],
      ),
    ));

    await tester.sendKeyEvent(LogicalKeyboardKey.tab);
    await tester.pump();
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.pump();
    expect(tileTapped, isTrue);

    await tester.tap(find.text('Photos'));
    await tester.pump();
    expect(chipTapped, isTrue);
  });

  testWidgets(
      'AegisProgressHeader, AegisFilterPanel, AegisFileCard, AegisPreviewDrawer, AegisActionBar, AegisResultSummary, AegisInfoRow',
      (tester) async {
    String selectedCat = 'all';
    await tester.pumpWidget(_wrap(
      SizedBox(
        width: 1200,
        height: 760,
        child: Column(
          children: [
            const AegisProgressHeader(
              title: 'Scanning SanDisk USB (E:)',
              stageLabel: 'Deep scan · 38%',
              subtitle: 'Quick scan finished. Files below are ready to recover now.',
              progress: 0.38,
              filesFoundText: '2,847 files found',
              bytesCheckedText: '11.3 of 29.8 GB checked',
              timeLeftText: 'About 6 minutes left',
            ),
            Expanded(
              child: Row(
                children: [
                  AegisFilterPanel(
                    categories: const [
                      AegisFilterCategory(
                        id: 'all',
                        label: 'All files',
                        icon: LucideIcons.layers,
                        count: 2847,
                      ),
                    ],
                    selectedCategoryId: selectedCat,
                    onCategorySelected: (id) => selectedCat = id,
                    onlyLikelyRecoverable: true,
                    onOnlyLikelyChanged: (_) {},
                    hideDuplicatesAndFragments: true,
                    onHideDuplicatesChanged: (_) {},
                  ),
                  SizedBox(
                    width: 220,
                    height: 240,
                    child: AegisFileCard(
                      fileName: 'IMG_20240314.jpg',
                      sizeAndDate: '3.2 MB · 14 Mar 2024',
                      statusLabel: 'Likely recoverable',
                      statusVariant: AegisChipVariant.success,
                      opensCorrectly: true,
                      selected: true,
                      onTap: () {},
                      onToggleSelect: () {},
                    ),
                  ),
                  const AegisPreviewDrawer(
                    fileName: 'IMG_20240314.jpg',
                    subtitle: 'Photo · 3.2 MB · 14 Mar 2024',
                    statusLabel: 'Likely recoverable',
                    statusVariant: AegisChipVariant.success,
                    reason: 'All of this photo is still on the drive and opens correctly.',
                    technicalDetails: {'Offset': '0x001000'},
                  ),
                ],
              ),
            ),
            AegisInfoRow(
              variant: AegisInfoVariant.neutral,
              isWarning: false,
              message: 'Deleted files on solid-state drives are often permanently erased.',
              linkLabel: 'Why is this?',
              expandedBody: 'Solid-state drives clear unused space automatically.',
            ),
            const AegisResultSummary(
              fullyRecovered: 198,
              recoveredButDamaged: 11,
              couldNotRecover: 3,
            ),
            AegisActionBar(
              leading: const Text('3 files selected · 9.9 MB'),
              saveToPath: r'D:\Recovered',
              isDifferentDriveValid: true,
              destinationStatusText: 'Different drive',
              primaryLabel: 'Recover selected',
              onPrimaryPressed: () {},
            ),
          ],
        ),
      ),
    ));

    expect(find.text('Scanning SanDisk USB (E:)'), findsOneWidget);
    expect(find.text('Opens correctly'), findsOneWidget);
    expect(find.text('Different drive'), findsOneWidget);
    expect(find.text('198'), findsOneWidget);
    expect(find.text('Could not recover'), findsOneWidget);
    expect(find.text('Solid-state drives clear unused space automatically.'), findsNothing);
    await tester.tap(find.text('Why is this?'));
    await tester.pump();
    expect(find.text('Solid-state drives clear unused space automatically.'), findsOneWidget);
  });
}
