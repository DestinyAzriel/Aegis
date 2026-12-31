// Copy-lint test for AegisRecover Simple Mode strings.
// Enforces that user-facing Simple Mode copy contains no forensic/storage jargon
// and no overpromising or deceptive marketing claims.

import 'dart:convert';
import 'dart:io';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('Simple Mode Copy-Lint Rules', () {
    late Map<String, dynamic> arbMap;

    setUpAll(() {
      // Find and load intl_en.arb
      final candidates = [
        File('lib/l10n/intl_en.arb'),
        File('aegis_forensic_desktop/lib/l10n/intl_en.arb'),
      ];
      File? arbFile;
      for (final f in candidates) {
        if (f.existsSync()) {
          arbFile = f;
          break;
        }
      }
      expect(arbFile, isNotNull, reason: 'intl_en.arb must exist');
      final content = arbFile!.readAsStringSync();
      arbMap = jsonDecode(content) as Map<String, dynamic>;
    });

    // Jargon blocklist (forbidden in Simple Mode)
    final jargonBlocklist = [
      RegExp(r'\bLBA\b', caseSensitive: false),
      RegExp(r'\bsector\b', caseSensitive: false),
      RegExp(r'\bcluster\b', caseSensitive: false),
      RegExp(r'\binode\b', caseSensitive: false),
      RegExp(r'\bMFT\b', caseSensitive: false),
      RegExp(r'\bcarv(e|ing)\b', caseSensitive: false),
      RegExp(r'\bforensic\b', caseSensitive: false),
      RegExp(r'\bhex\b', caseSensitive: false),
      RegExp(r'\bmagic\b', caseSensitive: false),
    ];

    // Marketing claims blocklist (forbidden overpromises)
    final marketingBlocklist = [
      RegExp(r'\bguaranteed?\b', caseSensitive: false),
      RegExp(r'100%', caseSensitive: false),
      RegExp(r'\balways\b', caseSensitive: false),
      RegExp(r'\bnever fails?\b', caseSensitive: false),
      RegExp(r'\bindustry-leading\b', caseSensitive: false),
      RegExp(r'\bAI-first\b', caseSensitive: false),
      RegExp(r'\bbest in class\b', caseSensitive: false),
      RegExp(r'\bcompliant\b', caseSensitive: false),
      RegExp(r'\bcertified\b', caseSensitive: false),
    ];

    test('no jargon in simple.* copy keys', () {
      final violations = <String>[];
      for (final entry in arbMap.entries) {
        if (!entry.key.startsWith('simple_') && !entry.key.startsWith('simple.')) continue;
        if (entry.key.startsWith('@')) continue;
        final text = entry.value.toString();

        for (final pattern in jargonBlocklist) {
          if (pattern.hasMatch(text)) {
            violations.add('Key "${entry.key}" contains forbidden jargon match "${pattern.pattern}": "$text"');
          }
        }
      }
      expect(violations, isEmpty, reason: 'Found jargon violations:\n${violations.join('\n')}');
    });

    test('no marketing claims or overpromising in simple.* copy keys', () {
      final violations = <String>[];
      for (final entry in arbMap.entries) {
        if (!entry.key.startsWith('simple_') && !entry.key.startsWith('simple.')) continue;
        if (entry.key.startsWith('@')) continue;
        final text = entry.value.toString();

        for (final pattern in marketingBlocklist) {
          if (pattern.hasMatch(text)) {
            violations.add('Key "${entry.key}" contains forbidden marketing claim "${pattern.pattern}": "$text"');
          }
        }
      }
      expect(violations, isEmpty, reason: 'Found marketing claim violations:\n${violations.join('\n')}');
    });

    test('simple.* keys exist and cover primary user interactions', () {
      final simpleKeys = arbMap.keys.where((k) => k.startsWith('simple_') && !k.startsWith('@')).toList();
      expect(simpleKeys.length, greaterThanOrEqualTo(25), reason: 'Expected at least 25 simple.* keys');
    });

    test('no marketing claims or compliance overclaims in expert.* copy keys', () {
      final violations = <String>[];
      for (final entry in arbMap.entries) {
        if (!entry.key.startsWith('expert_') && !entry.key.startsWith('expert.')) continue;
        if (entry.key.startsWith('@')) continue;
        final text = entry.value.toString();

        for (final pattern in marketingBlocklist) {
          if (pattern.hasMatch(text)) {
            // Allow explicit honesty disclaimer "not a guarantee"
            if (pattern.pattern.contains('guarantee') &&
                text.toLowerCase().contains('not a guarantee')) {
              continue;
            }
            violations.add('Key "${entry.key}" contains forbidden claim "${pattern.pattern}": "$text"');
          }
        }
      }
      expect(violations, isEmpty, reason: 'Found expert.* claim violations:\n${violations.join('\n')}');
    });

    test('expert.* keys exist and cover core forensic workspace labels', () {
      final expertKeys = arbMap.keys.where((k) => k.startsWith('expert_') && !k.startsWith('@')).toList();
      expect(expertKeys.length, greaterThanOrEqualTo(25), reason: 'Expected at least 25 expert.* keys');
    });
  });
}
