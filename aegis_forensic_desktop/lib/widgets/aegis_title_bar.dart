import 'dart:math' as math;

import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:window_manager/window_manager.dart';
import '../providers/simple_recovery_providers.dart';
import '../services/demo_mode.dart';

/// Unified 56 px custom title bar and top navigation row.
///
/// Layout:
/// - Left: `AegisBrandLockup` (24 px mark + "Aegis Recover" 15/600)
/// - Centre: empty draggable window region only
/// - Right: `Simple | Professional` segmented control + Windows-style
///   minimise / maximise / close caption buttons.
///
/// Empty space is draggable (`DragToMoveArea`) and supports double-click to
/// toggle maximise/restore.
class AegisTitleBar extends ConsumerStatefulWidget {
  final bool isDark;
  final Color? surfaceColor;
  final Color? borderColor;

  const AegisTitleBar({
    super.key,
    this.isDark = false,
    this.surfaceColor,
    this.borderColor,
  });

  @override
  ConsumerState<AegisTitleBar> createState() => _AegisTitleBarState();
}

class _AegisTitleBarState extends ConsumerState<AegisTitleBar>
    with WindowListener {
  bool _isMaximized = false;

  @override
  void initState() {
    super.initState();
    try {
      windowManager.addListener(this);
      _syncMaximized();
    } catch (_) {
      // Safe in headless widget tests where window_manager is uninitialized.
    }
  }

  Future<void> _syncMaximized() async {
    try {
      final max = await windowManager.isMaximized();
      if (mounted && max != _isMaximized) {
        setState(() => _isMaximized = max);
      }
    } catch (_) {}
  }

  @override
  void onWindowMaximize() {
    if (mounted) setState(() => _isMaximized = true);
  }

  @override
  void onWindowUnmaximize() {
    if (mounted) setState(() => _isMaximized = false);
  }

  @override
  void dispose() {
    try {
      windowManager.removeListener(this);
    } catch (_) {}
    super.dispose();
  }

  Future<void> _toggleMaximize() async {
    try {
      if (await windowManager.isMaximized()) {
        await windowManager.unmaximize();
      } else {
        await windowManager.maximize();
      }
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    final mode = ref.watch(appModeProvider);
    final Color surface = widget.surfaceColor ??
        (widget.isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight);
    final Color border = widget.borderColor ??
        (widget.isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight);

    return MediaQuery.withClampedTextScaling(
      maxScaleFactor: 1.5,
      child: Container(
        height: AegisTokens.heightTopBar,
        decoration: BoxDecoration(
          color: surface,
          border: Border(
            bottom: BorderSide(color: border, width: AegisTokens.borderWidth),
          ),
        ),
        child: LayoutBuilder(
          builder: (context, constraints) => Row(
            children: [
              const SizedBox(width: 24),
              ConstrainedBox(
                constraints: BoxConstraints(
                  maxWidth: math.max(110.0, constraints.maxWidth * 0.40),
                ),
                child: AegisBrandLockup(
                  height: 24,
                  fontSize: 15,
                  isDark: widget.isDark,
                ),
              ),
              if (DemoModeConfig.isDemo) ...[
                const SizedBox(width: 12),
                AegisChip(
                  label: 'Demo data',
                  variant: AegisChipVariant.warning,
                  isDark: widget.isDark,
                ),
              ],
              Expanded(
                child: GestureDetector(
                  behavior: HitTestBehavior.translucent,
                  onDoubleTap: _toggleMaximize,
                  child: DragToMoveArea(
                    child: const SizedBox(height: AegisTokens.heightTopBar),
                  ),
                ),
              ),
              AegisSegmentedControl<AppMode>(
                values: const [AppMode.simple, AppMode.professional],
                selected: mode,
                labelBuilder: (m) =>
                    m == AppMode.simple ? 'Simple' : 'Professional',
                onChanged: (m) => ref.read(appModeProvider.notifier).state = m,
                isDark: widget.isDark,
              ),
              const SizedBox(width: 12),
              _WindowCaptionButtons(
                isMaximized: _isMaximized,
                isDark: widget.isDark,
                onMinimize: () async {
                  try {
                    await windowManager.minimize();
                  } catch (_) {}
                },
                onMaximizeRestore: _toggleMaximize,
                onClose: () async {
                  try {
                    await windowManager.close();
                  } catch (_) {}
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _WindowCaptionButtons extends StatelessWidget {
  final bool isMaximized;
  final bool isDark;
  final VoidCallback onMinimize;
  final VoidCallback onMaximizeRestore;
  final VoidCallback onClose;

  const _WindowCaptionButtons({
    required this.isMaximized,
    required this.isDark,
    required this.onMinimize,
    required this.onMaximizeRestore,
    required this.onClose,
  });

  @override
  Widget build(BuildContext context) {
    final Color iconColor =
        isDark ? SimpleTheme.textPrimaryDark : SimpleTheme.textPrimaryLight;
    final Color hoverBg =
        isDark ? SimpleTheme.borderDark : AegisTokens.lightTrack;

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        _CaptionButton(
          tooltip: 'Minimise',
          icon: Icons.remove,
          iconColor: iconColor,
          hoverBg: hoverBg,
          onTap: onMinimize,
        ),
        _CaptionButton(
          tooltip: isMaximized ? 'Restore' : 'Maximise',
          icon: isMaximized ? Icons.filter_none : Icons.crop_square,
          iconSize: isMaximized ? 13 : 14,
          iconColor: iconColor,
          hoverBg: hoverBg,
          onTap: onMaximizeRestore,
        ),
        _CaptionButton(
          tooltip: 'Close',
          icon: Icons.close,
          iconColor: iconColor,
          hoverBg: SimpleTheme.dangerLight,
          hoverIconColor: Colors.white,
          onTap: onClose,
        ),
      ],
    );
  }
}

class _CaptionButton extends StatefulWidget {
  final String tooltip;
  final IconData icon;
  final double iconSize;
  final Color iconColor;
  final Color hoverBg;
  final Color? hoverIconColor;
  final VoidCallback onTap;

  const _CaptionButton({
    required this.tooltip,
    required this.icon,
    this.iconSize = 15,
    required this.iconColor,
    required this.hoverBg,
    this.hoverIconColor,
    required this.onTap,
  });

  @override
  State<_CaptionButton> createState() => _CaptionButtonState();
}

class _CaptionButtonState extends State<_CaptionButton> {
  bool _hovered = false;

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message: widget.tooltip,
      child: MouseRegion(
        onEnter: (_) => setState(() => _hovered = true),
        onExit: (_) => setState(() => _hovered = false),
        cursor: SystemMouseCursors.click,
        child: GestureDetector(
          onTap: widget.onTap,
          child: Container(
            width: 44,
            height: AegisTokens.heightTopBar,
            color: _hovered ? widget.hoverBg : Colors.transparent,
            alignment: Alignment.center,
            child: Icon(
              widget.icon,
              size: widget.iconSize,
              color: _hovered
                  ? (widget.hoverIconColor ?? widget.iconColor)
                  : widget.iconColor,
            ),
          ),
        ),
      ),
    );
  }
}
