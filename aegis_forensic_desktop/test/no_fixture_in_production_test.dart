import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:aegis_forensic_desktop/services/demo_mode.dart';

void main() {
  group('Production Code Cleanliness & Demo Isolation', () {
    test('Release builds strictly cannot enable demo mode', () {
      // In a release build, computeIsDemo must return false regardless of dart-define
      expect(
        DemoModeConfig.computeIsDemo(isRelease: true, dartDefineValue: true),
        isFalse,
      );
      expect(
        DemoModeConfig.computeIsDemo(isRelease: true, dartDefineValue: false),
        isFalse,
      );
      // Only debug/profile builds can enable demo mode if flag is provided
      expect(
        DemoModeConfig.computeIsDemo(isRelease: false, dartDefineValue: true),
        isTrue,
      );
      expect(
        DemoModeConfig.computeIsDemo(isRelease: false, dartDefineValue: false),
        isFalse,
      );
    });

    test('Production lib/ (excluding demo/ directory) contains no sample file names or canned simulation routines', () {
      final libDir = Directory('lib');
      expect(libDir.existsSync(), isTrue, reason: 'lib directory must exist');

      final forbiddenPatterns = [
        'IMG_4821',
        'IMG_4822',
        'Receipt_Oct',
        'Report_final',
        'VID_0093',
        '_stepMockProgress',
        'rec_local_mock',
        'MW-2026-014',
        'WDC WD10EZEX',
        'Mwafulirwa',
        'Budget_2024',
        'IMG_20240314',
        'Photo 0412',
      ];

      final violations = <String>[];

      for (final entity in libDir.listSync(recursive: true)) {
        if (entity is File && entity.path.endsWith('.dart')) {
          // Normalize separators
          final normalizedPath = entity.path.replaceAll(r'\', '/');
          // Allow demo/ directory
          if (normalizedPath.contains('lib/demo/')) continue;

          final content = entity.readAsStringSync();
          for (final pattern in forbiddenPatterns) {
            if (content.contains(pattern)) {
              violations.add('${entity.path}: contains forbidden pattern "$pattern"');
            }
          }
        }
      }

      expect(
        violations,
        isEmpty,
        reason: 'Production code must not contain mockup fixtures or fake simulation methods:\n${violations.join('\n')}',
      );
    });
  });
}
