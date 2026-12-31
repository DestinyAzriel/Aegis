import 'dart:io';
import 'dart:ui' as ui;

import 'package:aegis_ui/aegis_ui.dart';
import 'package:aegis_forensic_desktop/widgets/splash_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final logoDir = Directory('../docs/screenshots/logo');
  if (!logoDir.existsSync()) {
    logoDir.createSync(recursive: true);
  }

  Future<void> captureBoundaryPng(
    WidgetTester tester,
    GlobalKey key,
    String filename,
  ) async {
    final boundary =
        key.currentContext!.findRenderObject() as RenderRepaintBoundary;
    await tester.runAsync(() async {
      final image = await boundary.toImage(pixelRatio: 1.0);
      final byteData = await image.toByteData(format: ui.ImageByteFormat.png);
      final file = File('${logoDir.path}/$filename');
      file.writeAsBytesSync(byteData!.buffer.asUint8List());
      expect(file.existsSync(), isTrue);
      expect(file.lengthSync(), greaterThan(0));
    });
  }

  group('Cut A Brand Mark Multi-Resolution & Tone Review Board', () {
    const sizes = [16.0, 24.0, 32.0, 48.0, 96.0];

    for (final size in sizes) {
      for (final variant in AegisBrandVariant.values) {
        testWidgets(
          'Renders Cut A at ${size.toInt()}px (${variant.name})',
          (tester) async {
            final key = GlobalKey();
            final bg = variant == AegisBrandVariant.dark
                ? const Color(0xFF12161C)
                : Colors.white;
            tester.view.physicalSize = Size(size + 16, size + 16);
            tester.view.devicePixelRatio = 1.0;
            addTearDown(tester.view.resetPhysicalSize);

            await tester.pumpWidget(
              MaterialApp(
                debugShowCheckedModeBanner: false,
                home: Scaffold(
                  backgroundColor: bg,
                  body: Center(
                    child: RepaintBoundary(
                      key: key,
                      child: Container(
                        width: size + 8,
                        height: size + 8,
                        color: bg,
                        alignment: Alignment.center,
                        child: AegisBrandMark(
                          size: size,
                          variant: variant,
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            );
            await tester.pump();

            expect(find.byType(AegisBrandMark), findsOneWidget);
            expect(find.byType(CustomPaint), findsWidgets);
            final mark = tester.widget<AegisBrandMark>(find.byType(AegisBrandMark));
            expect(mark.semanticsLabel, 'Aegis Recover logo');

            await captureBoundaryPng(
              tester,
              key,
              'mark_${size.toInt()}px_${variant.name}.png',
            );
          },
        );
      }
    }

    for (final scale in [1.0, 1.25, 1.5]) {
      testWidgets(
        'App header AegisBrandLockup renders cleanly at ${(scale * 100).toInt()}% scaling',
        (tester) async {
          final key = GlobalKey();
          tester.view.physicalSize = const Size(360, 80);
          tester.view.devicePixelRatio = 1.0;
          addTearDown(tester.view.resetPhysicalSize);

          await tester.pumpWidget(
            MaterialApp(
              debugShowCheckedModeBanner: false,
              home: MediaQuery(
                data: MediaQueryData(textScaler: TextScaler.linear(scale)),
                child: Scaffold(
                  backgroundColor: AegisTokens.lightSurface,
                  body: Center(
                    child: RepaintBoundary(
                      key: key,
                      child: Container(
                        color: AegisTokens.lightSurface,
                        padding: const EdgeInsets.symmetric(
                          horizontal: 16,
                          vertical: 12,
                        ),
                        child: const AegisBrandLockup(
                          height: 24,
                          fontSize: 15,
                          isDark: false,
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),
          );
          await tester.pump();

          expect(tester.takeException(), isNull);
          expect(find.text('Aegis Recover'), findsOneWidget);
          expect(find.byType(AegisBrandMark), findsOneWidget);

          await captureBoundaryPng(
            tester,
            key,
            'header_${(scale * 100).toInt()}pct.png',
          );
        },
      );
    }

    testWidgets('Full horizontal lockup renders Aegis + DATA RECOVERY', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: Center(
              child: AegisBrandLockup(height: 48, showSubtitle: true, isDark: false),
            ),
          ),
        ),
      );

      expect(find.text('Aegis'), findsOneWidget);
      expect(find.text('DATA RECOVERY'), findsOneWidget);
    });

    testWidgets('Splash screen renders Cut A mark inside light disc', (tester) async {
      final key = GlobalKey();
      tester.view.physicalSize = const Size(1280, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);

      await tester.pumpWidget(
        MaterialApp(
          debugShowCheckedModeBanner: false,
          home: RepaintBoundary(
            key: key,
            child: const AegisSplashScreen(
              stage: StartupStage.connecting,
              progress: 0.5,
              statusText: 'Starting recovery service...',
            ),
          ),
        ),
      );
      await tester.pump();

      expect(tester.takeException(), isNull);
      expect(find.byType(AegisBrandMark), findsOneWidget);
      final mark = tester.widget<AegisBrandMark>(find.byType(AegisBrandMark));
      expect(mark.size, 85);
      expect(mark.variant, AegisBrandVariant.light);

      await captureBoundaryPng(tester, key, 'splash_screen.png');
    });
  });
}
