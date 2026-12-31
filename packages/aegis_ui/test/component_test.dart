import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:aegis_ui/aegis_ui.dart';

void main() {
  testWidgets('AegisBrandMark & AegisBrandLockup render with semantics', (
    tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: Column(
            children: [
              AegisBrandMark(size: 16, variant: AegisBrandVariant.light),
              AegisBrandMark(size: 32, variant: AegisBrandVariant.dark),
              AegisBrandLockup(height: 32, isDark: true),
            ],
          ),
        ),
      ),
    );
    expect(find.byType(AegisBrandMark), findsNWidgets(3));
    expect(find.text('Aegis Recover'), findsOneWidget);
    expect(find.bySemanticsLabel('Aegis Recover logo'), findsNWidgets(3));
  });

  testWidgets('RecoverabilityBadge renders exact honest wording', (
    tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: Column(
            children: [
              RecoverabilityBadge(recoverability: 'intact'),
              RecoverabilityBadge(
                recoverability: 'partial',
                overwrittenPercent: 0.62,
                isExperimental: true,
              ),
              RecoverabilityBadge(recoverability: 'overwritten'),
            ],
          ),
        ),
      ),
    );
    expect(find.text('Likely recoverable'), findsOneWidget);
    expect(find.text('Partly damaged · 62%'), findsOneWidget);
    expect(find.text('Experimental'), findsOneWidget);
    expect(find.text('Probably lost'), findsOneWidget);
  });

  test('AegisFormatters formats sizes, counts, and hex offsets', () {
    expect(AegisFormatters.formatBytes(512), '512 B');
    expect(AegisFormatters.formatBytes(1024 * 1024 * 3), '3.0 MB');
    expect(AegisFormatters.formatCount(1234567), '1,234,567');
    expect(AegisFormatters.formatHexOffset(4096), '00001000');
  });
}
