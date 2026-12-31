import 'dart:math' as math;
import 'package:flutter/material.dart';

/// WCAG 2.1 relative luminance and contrast ratio calculator.
class ContrastChecker {
  ContrastChecker._();

  /// Relative luminance of [color] in `[0.0, 1.0]`.
  static double relativeLuminance(Color color) {
    double linearize(double channel) {
      return channel <= 0.04045
          ? channel / 12.92
          : math.pow((channel + 0.055) / 1.055, 2.4).toDouble();
    }

    final r = linearize(color.r);
    final g = linearize(color.g);
    final b = linearize(color.b);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }

  /// Contrast ratio between [foreground] and [background] in `[1.0, 21.0]`.
  static double contrastRatio(Color foreground, Color background) {
    final l1 = relativeLuminance(foreground);
    final l2 = relativeLuminance(background);
    final lighter = math.max(l1, l2);
    final darker = math.min(l1, l2);
    return (lighter + 0.05) / (darker + 0.05);
  }

  /// True if [foreground] on [background] meets WCAG AA normal text (>= 4.5:1).
  static bool meetsAaText(Color foreground, Color background) =>
      contrastRatio(foreground, background) >= 4.5;

  /// True if [foreground] on [background] meets WCAG AAA normal text (>= 7.0:1).
  static bool meetsAaaText(Color foreground, Color background) =>
      contrastRatio(foreground, background) >= 7.0;

  /// True if [foreground] on [background] meets WCAG AA graphical/large (>= 3.0:1).
  static bool meetsAaUi(Color foreground, Color background) =>
      contrastRatio(foreground, background) >= 3.0;
}
