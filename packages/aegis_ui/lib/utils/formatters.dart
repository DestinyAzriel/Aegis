/// Formatting utilities for sizes, offsets, and counts across both modes.
class AegisFormatters {
  AegisFormatters._();

  /// Formats a byte count into human-readable units (B, KB, MB, GB, TB).
  static String formatBytes(int bytes) {
    if (bytes < 0) return '0 B';
    if (bytes < 1024) return '$bytes B';
    if (bytes < 1024 * 1024) {
      return '${(bytes / 1024).toStringAsFixed(0)} KB';
    }
    if (bytes < 1024 * 1024 * 1024) {
      return '${(bytes / (1024 * 1024)).toStringAsFixed(1)} MB';
    }
    if (bytes < 1024 * 1024 * 1024 * 1024) {
      return '${(bytes / (1024 * 1024 * 1024)).toStringAsFixed(1)} GB';
    }
    return '${(bytes / (1024 * 1024 * 1024 * 1024)).toStringAsFixed(2)} TB';
  }

  /// Formats a non-negative integer with comma thousand separators.
  static String formatCount(int count) {
    final s = count.toString();
    final buf = StringBuffer();
    for (int i = 0; i < s.length; i++) {
      if (i > 0 && (s.length - i) % 3 == 0) {
        buf.write(',');
      }
      buf.write(s[i]);
    }
    return buf.toString();
  }

  /// Formats a byte offset as 8-digit (or wider) uppercase hex.
  static String formatHexOffset(int offset, {int width = 8}) {
    return offset.toRadixString(16).toUpperCase().padLeft(width, '0');
  }
}
