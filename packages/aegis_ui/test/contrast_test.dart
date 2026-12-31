import 'package:flutter_test/flutter_test.dart';
import 'package:aegis_ui/aegis_ui.dart';

void main() {
  group('Professional Mode Token Contrast Matrix', () {
    for (final variant in AegisThemeVariant.values) {
      final tokens = AegisTokens.professionalTokens(variant);
      final minText = variant == AegisThemeVariant.highContrast ? 7.0 : 4.5;

      test('${variant.name}: textPrimary on background >= $minText:1', () {
        expect(
          ContrastChecker.contrastRatio(tokens.textPrimary, tokens.background),
          greaterThanOrEqualTo(minText),
        );
      });

      test('${variant.name}: textPrimary on panel >= $minText:1', () {
        expect(
          ContrastChecker.contrastRatio(tokens.textPrimary, tokens.panel),
          greaterThanOrEqualTo(minText),
        );
      });

      test('${variant.name}: textPrimary on selectedRow >= $minText:1', () {
        expect(
          ContrastChecker.contrastRatio(tokens.textPrimary, tokens.selectedRow),
          greaterThanOrEqualTo(minText),
        );
      });

      test('${variant.name}: textMuted on background >= $minText:1', () {
        expect(
          ContrastChecker.contrastRatio(tokens.textMuted, tokens.background),
          greaterThanOrEqualTo(minText),
        );
      });

      test('${variant.name}: textMuted on panel >= $minText:1', () {
        expect(
          ContrastChecker.contrastRatio(tokens.textMuted, tokens.panel),
          greaterThanOrEqualTo(minText),
        );
      });

      test('${variant.name}: primary on panel >= $minText:1', () {
        expect(
          ContrastChecker.contrastRatio(tokens.primary, tokens.panel),
          greaterThanOrEqualTo(minText),
        );
      });

      test('${variant.name}: onPrimary on primary >= $minText:1', () {
        expect(
          ContrastChecker.contrastRatio(tokens.onPrimary, tokens.primary),
          greaterThanOrEqualTo(minText),
        );
      });

      test('${variant.name}: semantic status colors on panel >= $minText:1', () {
        expect(
          ContrastChecker.contrastRatio(tokens.success, tokens.panel),
          greaterThanOrEqualTo(minText),
        );
        expect(
          ContrastChecker.contrastRatio(tokens.warning, tokens.panel),
          greaterThanOrEqualTo(minText),
        );
        expect(
          ContrastChecker.contrastRatio(tokens.danger, tokens.panel),
          greaterThanOrEqualTo(minText),
        );
      });
    }
  });
}
