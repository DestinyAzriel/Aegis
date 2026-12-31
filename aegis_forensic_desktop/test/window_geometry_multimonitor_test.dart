import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:screen_retriever/screen_retriever.dart';
import 'package:aegis_forensic_desktop/services/window_geometry_service.dart';

void main() {
  group('WindowGeometryService Multi-Monitor Hot-Plugging & Off-Screen Recovery', () {
    // Standard primary display (1080p with taskbar)
    final primary1080p = Display(
      id: 'disp_primary_1',
      name: 'Primary 1080p',
      size: const Size(1920, 1080),
      visiblePosition: Offset.zero,
      visibleSize: const Size(1920, 1040),
    );

    // Secondary monitor to the right at (1920, 0)
    final secondaryRight = Display(
      id: 'disp_secondary_right',
      name: 'Secondary Right 1080p',
      size: const Size(1920, 1080),
      visiblePosition: const Offset(1920, 0),
      visibleSize: const Size(1920, 1040),
    );

    // Secondary monitor to the left at (-1920, 0)
    final secondaryLeft = Display(
      id: 'disp_secondary_left',
      name: 'Secondary Left 1080p',
      size: const Size(1920, 1080),
      visiblePosition: const Offset(-1920, 0),
      visibleSize: const Size(1920, 1040),
    );

    test('1. First launch (no saved geometry) centers 85% of primary work area', () {
      final result = WindowGeometryService.calculateSafeGeometry(
        displays: [primary1080p],
        primaryDisplay: primary1080p,
        savedGeometry: null,
      );

      expect(result.wasRepositioned, isFalse);
      expect(result.isMaximized, isFalse);
      expect(result.size.width, closeTo(1920 * 0.85, 0.1));
      expect(result.size.height, closeTo(1040 * 0.85, 0.1));
      // Centered horizontally: (1920 - 1632) / 2 = 144
      expect(result.position.dx, closeTo((1920 - result.size.width) / 2, 0.1));
      expect(result.position.dy, closeTo((1040 - result.size.height) / 2, 0.1));
    });

    test('2. Window on primary monitor restores without repositioning', () {
      final saved = {
        'x': 200.0,
        'y': 150.0,
        'width': 1200.0,
        'height': 750.0,
        'isMaximized': false,
      };

      final result = WindowGeometryService.calculateSafeGeometry(
        displays: [primary1080p],
        primaryDisplay: primary1080p,
        savedGeometry: saved,
      );

      expect(result.wasRepositioned, isFalse);
      expect(result.position.dx, 200.0);
      expect(result.position.dy, 150.0);
      expect(result.size.width, 1200.0);
      expect(result.size.height, 750.0);
    });

    test('3. Window on secondary right monitor remains when secondary is connected', () {
      final saved = {
        'x': 2100.0,
        'y': 100.0,
        'width': 1400.0,
        'height': 800.0,
        'isMaximized': false,
      };

      final result = WindowGeometryService.calculateSafeGeometry(
        displays: [primary1080p, secondaryRight],
        primaryDisplay: primary1080p,
        savedGeometry: saved,
      );

      expect(result.wasRepositioned, isFalse);
      expect(result.activeDisplayId, 'disp_secondary_right');
      expect(result.position.dx, 2100.0);
      expect(result.position.dy, 100.0);
      expect(result.size.width, 1400.0);
      expect(result.size.height, 800.0);
    });

    test('4. Secondary monitor hot-unplug: Window on disconnected right monitor safely snaps to primary display', () {
      // User saved geometry while on secondary display at x=2100
      final saved = {
        'x': 2100.0,
        'y': 100.0,
        'width': 1400.0,
        'height': 800.0,
        'isMaximized': false,
      };

      // HDMI disconnected: only primary1080p is in connected displays
      final result = WindowGeometryService.calculateSafeGeometry(
        displays: [primary1080p],
        primaryDisplay: primary1080p,
        savedGeometry: saved,
      );

      expect(result.wasRepositioned, isTrue);
      expect(result.activeDisplayId, 'disp_primary_1');
      // Must be safely inside primary screen (0 <= x <= 1920)
      expect(result.position.dx, greaterThanOrEqualTo(0.0));
      expect(result.position.dx + result.size.width, lessThanOrEqualTo(1920.0));
      expect(result.position.dy, greaterThanOrEqualTo(0.0));
      expect(result.position.dy + result.size.height, lessThanOrEqualTo(1040.0));
    });

    test('5. Secondary monitor hot-unplug: Window on disconnected left monitor (-1500px) safely snaps to primary display', () {
      // User placed window on left monitor
      final saved = {
        'x': -1500.0,
        'y': 80.0,
        'width': 1200.0,
        'height': 700.0,
        'isMaximized': false,
      };

      // 5a. When secondary left is connected, window remains on left monitor
      final connectedResult = WindowGeometryService.calculateSafeGeometry(
        displays: [primary1080p, secondaryLeft],
        primaryDisplay: primary1080p,
        savedGeometry: saved,
      );
      expect(connectedResult.wasRepositioned, isFalse);
      expect(connectedResult.activeDisplayId, 'disp_secondary_left');
      expect(connectedResult.position.dx, -1500.0);

      // 5b. Left monitor disconnected: only primary monitor remains
      final disconnectedResult = WindowGeometryService.calculateSafeGeometry(
        displays: [primary1080p],
        primaryDisplay: primary1080p,
        savedGeometry: saved,
      );

      expect(disconnectedResult.wasRepositioned, isTrue);
      expect(disconnectedResult.activeDisplayId, 'disp_primary_1');
      // Must NOT be in negative coordinate space anymore
      expect(disconnectedResult.position.dx, greaterThanOrEqualTo(0.0));
      expect(disconnectedResult.position.dx + disconnectedResult.size.width, lessThanOrEqualTo(1920.0));
    });

    test('6. Window geometry clamping ensures size is never smaller than 960x600', () {
      final saved = {
        'x': 100.0,
        'y': 100.0,
        'width': 500.0, // Too small
        'height': 300.0, // Too small
        'isMaximized': false,
      };

      final result = WindowGeometryService.calculateSafeGeometry(
        displays: [primary1080p],
        primaryDisplay: primary1080p,
        savedGeometry: saved,
      );

      expect(result.size.width, greaterThanOrEqualTo(960.0));
      expect(result.size.height, greaterThanOrEqualTo(600.0));
    });

    test('7. Partial off-screen window is clamped so at least 200px header is accessible', () {
      // Window dragged mostly off the right edge: x = 1850 on 1920 screen with 1000px width
      final saved = {
        'x': 1850.0,
        'y': 100.0,
        'width': 1000.0,
        'height': 700.0,
        'isMaximized': false,
      };

      final result = WindowGeometryService.calculateSafeGeometry(
        displays: [primary1080p],
        primaryDisplay: primary1080p,
        savedGeometry: saved,
      );

      // Should be clamped so at least 200px remains on screen
      expect(result.position.dx, lessThanOrEqualTo(1920.0 - 200.0));
      expect(result.wasRepositioned, isTrue);
    });

    test('8. High-DPI scaled monitor (1280x720 work area) clamps oversized window correctly', () {
      final highDpiSmallScreen = Display(
        id: 'disp_high_dpi',
        name: 'High DPI Scaled Laptop',
        size: const Size(1280, 720),
        visiblePosition: Offset.zero,
        visibleSize: const Size(1280, 680),
      );

      final saved = {
        'x': 50.0,
        'y': 50.0,
        'width': 1800.0, // Larger than screen
        'height': 900.0,  // Larger than screen
        'isMaximized': false,
      };

      final result = WindowGeometryService.calculateSafeGeometry(
        displays: [highDpiSmallScreen],
        primaryDisplay: highDpiSmallScreen,
        savedGeometry: saved,
      );

      expect(result.size.width, lessThanOrEqualTo(1280.0));
      expect(result.size.height, lessThanOrEqualTo(680.0));
      expect(result.size.width, greaterThanOrEqualTo(960.0));
      expect(result.size.height, greaterThanOrEqualTo(600.0));
    });

    test('9. Maximized window on secondary monitor hot-unplug: Window marked maximized on disconnected secondary snaps to primary and preserves isMaximized', () {
      final savedMaximizedOnSecondary = {
        'x': 1920.0,
        'y': 0.0,
        'width': 1920.0,
        'height': 1080.0,
        'isMaximized': true,
      };

      // When secondary monitor is unplugged, only primary1080p is connected
      final result = WindowGeometryService.calculateSafeGeometry(
        displays: [primary1080p],
        primaryDisplay: primary1080p,
        savedGeometry: savedMaximizedOnSecondary,
      );

      expect(result.wasRepositioned, isTrue);
      expect(result.isMaximized, isTrue);
      expect(result.activeDisplayId, 'disp_primary_1');
      // Position must be centered within primary display
      expect(result.position.dx, greaterThanOrEqualTo(0.0));
      expect(result.position.dx + result.size.width, lessThanOrEqualTo(1920.0));
    });
  });
}
