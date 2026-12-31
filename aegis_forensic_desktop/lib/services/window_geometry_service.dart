import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:screen_retriever/screen_retriever.dart';
import 'package:window_manager/window_manager.dart';

/// Geometry calculation result for multi-monitor awareness and hot-plugging.
class WindowGeometryResult {
  final Size size;
  final Offset position;
  final bool isMaximized;
  final bool wasRepositioned;
  final String activeDisplayId;

  const WindowGeometryResult({
    required this.size,
    required this.position,
    required this.isMaximized,
    required this.wasRepositioned,
    required this.activeDisplayId,
  });
}

/// Manages desktop window geometry (size, position, maximized state)
/// with safe restoration, multi-monitor awareness, and work-area clamping.
class WindowGeometryService with WindowListener, WidgetsBindingObserver {
  static final WindowGeometryService instance = WindowGeometryService._();
  WindowGeometryService._();

  static const Size minWindowSize = Size(960, 600);
  static const double targetWorkAreaRatio = 0.85;

  File get _geometryFile {
    final home = Platform.environment['USERPROFILE'] ??
        Platform.environment['HOME'] ??
        '.';
    final dir = Directory('$home/.aegisrecover');
    if (!dir.existsSync()) {
      dir.createSync(recursive: true);
    }
    return File('${dir.path}/window_geometry.json');
  }

  /// Pure geometry calculation for multi-monitor awareness and hot-plugging.
  /// If [savedGeometry] is off-screen (e.g. secondary monitor unplugged),
  /// it clamps or centers the window safely onto an active display.
  static WindowGeometryResult calculateSafeGeometry({
    required List<Display> displays,
    required Display primaryDisplay,
    Map<String, dynamic>? savedGeometry,
    Size minWindowSize = minWindowSize,
    double targetRatio = targetWorkAreaRatio,
  }) {
    final Size primaryWorkArea = primaryDisplay.visibleSize ?? const Size(1280, 720);
    final Offset primaryOffset = primaryDisplay.visiblePosition ?? Offset.zero;

    final double defaultWidth = (primaryWorkArea.width * targetRatio)
        .clamp(minWindowSize.width, primaryWorkArea.width);
    final double defaultHeight = (primaryWorkArea.height * targetRatio)
        .clamp(minWindowSize.height, primaryWorkArea.height);

    final Size defaultSize = Size(defaultWidth, defaultHeight);
    final Offset defaultPosition = Offset(
      primaryOffset.dx + (primaryWorkArea.width - defaultWidth) / 2,
      primaryOffset.dy + (primaryWorkArea.height - defaultHeight) / 2,
    );

    if (savedGeometry == null) {
      return WindowGeometryResult(
        size: defaultSize,
        position: defaultPosition,
        isMaximized: false,
        wasRepositioned: false,
        activeDisplayId: primaryDisplay.id.toString(),
      );
    }

    final double savedX = (savedGeometry['x'] as num).toDouble();
    final double savedY = (savedGeometry['y'] as num).toDouble();
    final double savedW = (savedGeometry['width'] as num).toDouble();
    final double savedH = (savedGeometry['height'] as num).toDouble();
    final bool isMax = savedGeometry['isMaximized'] as bool? ?? false;

    final Rect savedRect = Rect.fromLTWH(savedX, savedY, savedW, savedH);

    // Check intersection with any connected display work area
    Display? matchingDisplay;
    Rect? matchingDisplayWorkArea;

    for (final display in displays) {
      final Size dSize = display.visibleSize ?? const Size(1280, 720);
      final Offset dOffset = display.visiblePosition ?? Offset.zero;
      final Rect dRect = Rect.fromLTWH(dOffset.dx, dOffset.dy, dSize.width, dSize.height);

      final intersection = savedRect.intersect(dRect);
      // Window is considered safely on this display if at least 200x200px is visible
      if (intersection.width >= 200 && intersection.height >= 200) {
        matchingDisplay = display;
        matchingDisplayWorkArea = dRect;
        break;
      }
    }

    if (matchingDisplay != null && matchingDisplayWorkArea != null) {
      if (isMax) {
        // Window is already maximized on an active connected display.
        // Windows deliberately sets offset to (-8, -8) or similar to hide frame borders;
        // do NOT clamp or reposition a maximized window on a connected display!
        return WindowGeometryResult(
          size: Size(savedW, savedH),
          position: Offset(savedX, savedY),
          isMaximized: true,
          wasRepositioned: false,
          activeDisplayId: matchingDisplay.id.toString(),
        );
      }

      // Safely clamped within the matching display
      final clampedW = savedW.clamp(minWindowSize.width, matchingDisplayWorkArea.width);
      final clampedH = savedH.clamp(minWindowSize.height, matchingDisplayWorkArea.height);
      final clampedX = savedX.clamp(
        matchingDisplayWorkArea.left,
        matchingDisplayWorkArea.right - 200,
      );
      final clampedY = savedY.clamp(
        matchingDisplayWorkArea.top,
        matchingDisplayWorkArea.bottom - 200,
      );

      final bool repositioned = (clampedX != savedX) || (clampedY != savedY);

      return WindowGeometryResult(
        size: Size(clampedW, clampedH),
        position: Offset(clampedX, clampedY),
        isMaximized: isMax,
        wasRepositioned: repositioned,
        activeDisplayId: matchingDisplay.id.toString(),
      );
    }

    // Off-screen recovery (e.g. secondary monitor was disconnected/unplugged)
    // Safely snap back to center of primary monitor, recalculating center for recovered dimensions
    final double recoveredW = savedW.clamp(minWindowSize.width, primaryWorkArea.width);
    final double recoveredH = savedH.clamp(minWindowSize.height, primaryWorkArea.height);
    final double recoveredX = primaryOffset.dx + (primaryWorkArea.width - recoveredW) / 2;
    final double recoveredY = primaryOffset.dy + (primaryWorkArea.height - recoveredH) / 2;

    return WindowGeometryResult(
      size: Size(recoveredW, recoveredH),
      position: Offset(recoveredX, recoveredY),
      isMaximized: isMax,
      wasRepositioned: true,
      activeDisplayId: primaryDisplay.id.toString(),
    );
  }

  /// Initialize window with proper sizing (80-90% work area, never off-screen)
  /// and restore persisted user geometry safely.
  Future<void> initializeWindow() async {
    await windowManager.ensureInitialized();
    windowManager.addListener(this);
    WidgetsBinding.instance.addObserver(this);

    // 1. Get connected displays
    List<Display> displays = [];
    Display? primaryDisplay;
    try {
      displays = await screenRetriever.getAllDisplays();
      primaryDisplay = await screenRetriever.getPrimaryDisplay();
    } catch (e) {
      debugPrint('screenRetriever error: $e');
    }

    primaryDisplay ??= Display(
      id: 'default_primary',
      name: 'Default Display',
      size: const Size(1920, 1080),
      visiblePosition: Offset.zero,
      visibleSize: const Size(1920, 1040),
    );

    if (displays.isEmpty) {
      displays = [primaryDisplay];
    }

    // 2. Compute safe geometry
    final saved = _loadSavedGeometry();
    final result = calculateSafeGeometry(
      displays: displays,
      primaryDisplay: primaryDisplay,
      savedGeometry: saved,
    );

    // 3. Configure window options
    final WindowOptions options = WindowOptions(
      size: result.size,
      minimumSize: minWindowSize,
      center: saved == null,
      backgroundColor: const Color(0xFF0F1F33),
      skipTaskbar: false,
      titleBarStyle: TitleBarStyle.hidden,
      title: 'Aegis Recover',
    );

    await windowManager.waitUntilReadyToShow(options, () async {
      await windowManager.setSize(result.size);
      if (saved != null) {
        await windowManager.setPosition(result.position);
      } else {
        await windowManager.setAlignment(Alignment.center);
      }

      if (result.isMaximized) {
        await windowManager.maximize();
      }

      await windowManager.show();
      await windowManager.focus();
    });
  }

  Timer? _metricsDebounce;
  bool _isAdjustingGeometry = false;

  @override
  void didChangeMetrics() {
    _metricsDebounce?.cancel();
    _metricsDebounce = Timer(const Duration(milliseconds: 150), () {
      ensureWindowWithinUsableDisplays();
    });
  }

  /// Called whenever monitor configuration or resolution changes at runtime
  /// (e.g. secondary HDMI monitor is disconnected while app is running).
  /// Debounced and mutex-guarded to prevent race conditions during rapid
  /// DirectX/WDDM display reconfiguration bursts.
  Future<void> ensureWindowWithinUsableDisplays() async {
    if (_isAdjustingGeometry) return;
    _isAdjustingGeometry = true;

    try {
      final List<Display> displays = await screenRetriever.getAllDisplays();
      final Display primary = await screenRetriever.getPrimaryDisplay();
      final bool isMax = await windowManager.isMaximized();

      final Size size = await windowManager.getSize();
      final Offset pos = await windowManager.getPosition();

      if (isMax) {
        // If window is currently maximized, check if its rect or center intersects any connected display.
        // Windows legitimately gives maximized windows negative frame coordinates (-8, -8) to hide borders.
        // If on an active display, do NOT reposition, unmaximize or touch the window!
        final windowCenter = Offset(pos.dx + size.width / 2, pos.dy + size.height / 2);
        final windowRect = Rect.fromLTWH(pos.dx, pos.dy, size.width, size.height);
        bool onConnectedDisplay = false;

        for (final display in displays) {
          final dSize = display.visibleSize ?? display.size;
          final dPos = display.visiblePosition ?? Offset.zero;
          final dRect = Rect.fromLTWH(dPos.dx, dPos.dy, dSize.width, dSize.height);
          final intersection = windowRect.intersect(dRect);
          if ((intersection.width >= 200 && intersection.height >= 200) || dRect.contains(windowCenter)) {
            onConnectedDisplay = true;
            break;
          }
        }

        if (onConnectedDisplay) {
          // Safely on a connected display. Do not touch or unmaximize!
          return;
        }
      }

      final result = calculateSafeGeometry(
        displays: displays,
        primaryDisplay: primary,
        savedGeometry: {
          'x': pos.dx,
          'y': pos.dy,
          'width': size.width,
          'height': size.height,
          'isMaximized': isMax,
        },
      );

      if (result.wasRepositioned) {
        debugPrint('[WindowGeometry] Monitor disconnected or window off-screen. Repositioning to ${result.position}');
        if (isMax) {
          // If window was maximized on the disconnected display, unmaximize first,
          // reposition onto primary work area, and re-maximize on the active display.
          await windowManager.unmaximize();
          await windowManager.setSize(result.size);
          await windowManager.setPosition(result.position);
          await windowManager.maximize();
        } else {
          await windowManager.setSize(result.size);
          await windowManager.setPosition(result.position);
        }
        _persistCurrentGeometry();
      }
    } catch (e) {
      debugPrint('[WindowGeometry] Error ensuring usable displays (retrying after settling): $e');
      // In case of transient DirectX/HWND swapchain recreation failure, retry once after delay
      await Future.delayed(const Duration(milliseconds: 300));
      try {
        final List<Display> displays = await screenRetriever.getAllDisplays();
        final Display primary = await screenRetriever.getPrimaryDisplay();
        final Size size = await windowManager.getSize();
        final Offset pos = await windowManager.getPosition();
        final result = calculateSafeGeometry(
          displays: displays,
          primaryDisplay: primary,
          savedGeometry: {'x': pos.dx, 'y': pos.dy, 'width': size.width, 'height': size.height},
        );
        if (result.wasRepositioned) {
          await windowManager.setSize(result.size);
          await windowManager.setPosition(result.position);
          _persistCurrentGeometry();
        }
      } catch (retryErr) {
        debugPrint('[WindowGeometry] Fallback reposition error: $retryErr');
      }
    } finally {
      _isAdjustingGeometry = false;
    }
  }

  Map<String, dynamic>? _loadSavedGeometry() {
    try {
      final file = _geometryFile;
      if (file.existsSync()) {
        final content = file.readAsStringSync();
        final data = json.decode(content) as Map<String, dynamic>;
        return {
          'x': (data['x'] as num).toDouble(),
          'y': (data['y'] as num).toDouble(),
          'width': (data['width'] as num).toDouble(),
          'height': (data['height'] as num).toDouble(),
          'isMaximized': data['isMaximized'] as bool? ?? false,
        };
      }
    } catch (e) {
      debugPrint('Failed to load window geometry: $e');
    }
    return null;
  }

  Timer? _persistDebounce;

  void _schedulePersist() {
    _persistDebounce?.cancel();
    _persistDebounce = Timer(const Duration(milliseconds: 300), () {
      _persistCurrentGeometry();
    });
  }

  Future<void> _persistCurrentGeometry() async {
    try {
      final bool isMax = await windowManager.isMaximized();
      final existing = _loadSavedGeometry();

      Map<String, dynamic> data;
      if (isMax) {
        // When maximized, keep previously saved normal bounds and only update isMaximized flag
        data = {
          'x': existing?['x'] ?? 0.0,
          'y': existing?['y'] ?? 0.0,
          'width': existing?['width'] ?? minWindowSize.width,
          'height': existing?['height'] ?? minWindowSize.height,
          'isMaximized': true,
        };
      } else {
        final Size size = await windowManager.getSize();
        final Offset pos = await windowManager.getPosition();
        data = {
          'x': pos.dx,
          'y': pos.dy,
          'width': size.width,
          'height': size.height,
          'isMaximized': false,
        };
      }

      await _geometryFile.writeAsString(json.encode(data), flush: true);
    } catch (_) {}
  }

  @override
  void onWindowResized() {
    _schedulePersist();
  }

  @override
  void onWindowMoved() {
    _schedulePersist();
  }

  @override
  void onWindowMaximize() {
    _schedulePersist();
  }

  @override
  void onWindowUnmaximize() {
    _schedulePersist();
  }

  void dispose() {
    _metricsDebounce?.cancel();
    _persistDebounce?.cancel();
    WidgetsBinding.instance.removeObserver(this);
    windowManager.removeListener(this);
  }
}
