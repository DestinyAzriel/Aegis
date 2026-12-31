import 'dart:convert';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../providers/session_state.dart';
import '../providers/simple_recovery_providers.dart';
import '../providers/startup_provider.dart';
import '../services/demo_mode.dart';
import '../views/simple/choose_location_view.dart';
import '../views/simple/done_view.dart';
import '../views/simple/scanning_view.dart';
import '../widgets/aegis_title_bar.dart';
import '../widgets/welcome_dialog.dart';

/// Top-level shell for Simple Mode (v3).
///
/// Renders:
/// - Unified 56 px custom title bar (`AegisTitleBar`) with:
///   - Left: 24 px Cut A mark + "Aegis Recover"
///   - Centre: 3-step `AegisStepper` (Choose -> Scan & review -> Recover)
///   - Right: Simple | Professional segmented control + Windows caption buttons
/// - Body: active step view with subtle transition
/// - Debug diagnostics overlay (Ctrl+Shift+D in debug builds)
/// - First-run welcome overlay
class SimpleShell extends ConsumerStatefulWidget {
  const SimpleShell({super.key});

  @override
  ConsumerState<SimpleShell> createState() => _SimpleShellState();
}

class _SimpleShellState extends ConsumerState<SimpleShell> {
  final FocusNode _focusNode = FocusNode();
  bool _showDiagnostics = false;

  @override
  void dispose() {
    _focusNode.dispose();
    super.dispose();
  }

  void _handleBackNavigation() {
    final step = ref.read(simpleStepProvider);
    switch (step) {
      case SimpleStep.chooseLocation:
        break;
      case SimpleStep.scanAndReview:
        // Going back to Choose never discards scan results.
        ref.read(simpleStepProvider.notifier).state = SimpleStep.chooseLocation;
        break;
      case SimpleStep.recover:
        ref.read(simpleStepProvider.notifier).state = SimpleStep.scanAndReview;
        break;
    }
  }

  void _handleStepTap(int targetIndex) {
    final currentStep = ref.read(simpleStepProvider);
    final hasScan = ref.read(activeRecoveryIdProvider) != null;
    final hasRecover = ref.read(restoreResultsProvider) != null;

    if (targetIndex == currentStep.index) return;

    if (targetIndex == 0) {
      // Going back to Choose never discards results.
      ref.read(simpleStepProvider.notifier).state = SimpleStep.chooseLocation;
    } else if (targetIndex == 1 && hasScan) {
      ref.read(simpleStepProvider.notifier).state = SimpleStep.scanAndReview;
    } else if (targetIndex == 2 && hasRecover) {
      ref.read(simpleStepProvider.notifier).state = SimpleStep.recover;
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final isHC = SimpleTheme.isHighContrast(context);
    final step = ref.watch(simpleStepProvider);
    final startup = ref.watch(startupProvider);
    final hasScan = ref.watch(activeRecoveryIdProvider) != null;
    final hasRecover = ref.watch(restoreResultsProvider) != null;
    final bool disableAnimations = MediaQuery.of(context).disableAnimations;

    final Color bgColor = isHC
        ? SimpleTheme.backgroundHC
        : (isDark ? SimpleTheme.backgroundDark : SimpleTheme.backgroundLight);
    final Color borderColor = isHC
        ? SimpleTheme.borderHC
        : (isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight);

    return Focus(
      focusNode: _focusNode,
      autofocus: true,
      onKeyEvent: (node, event) {
        if (event is KeyDownEvent) {
          if (HardwareKeyboard.instance.isAltPressed &&
              event.logicalKey == LogicalKeyboardKey.arrowLeft) {
            _handleBackNavigation();
            return KeyEventResult.handled;
          }
          if (HardwareKeyboard.instance.isControlPressed &&
              HardwareKeyboard.instance.isShiftPressed &&
              event.logicalKey == LogicalKeyboardKey.keyD) {
            setState(() => _showDiagnostics = !_showDiagnostics);
            return KeyEventResult.handled;
          }
        }
        return KeyEventResult.ignored;
      },
      child: Scaffold(
        backgroundColor: bgColor,
        body: Stack(
          children: [
            Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                AegisTitleBar(
                  isDark: isDark,
                  surfaceColor: isHC ? SimpleTheme.surfaceHC : null,
                  borderColor: isHC ? SimpleTheme.borderHC : null,
                ),
                Container(
                  height: AegisTokens.heightStepperRow,
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(horizontal: 24),
                  decoration: BoxDecoration(
                    color: bgColor,
                    border: Border(
                      bottom: BorderSide(
                        color: borderColor,
                        width: isHC ? 2.0 : AegisTokens.borderWidth,
                      ),
                    ),
                  ),
                  child: Center(
                    child: AegisStepper(
                      activeIndex: step.index,
                      isDark: isDark,
                      onStepTap: _handleStepTap,
                      steps: [
                        AegisStepItem(
                          label: 'Choose',
                          enabled: step != SimpleStep.chooseLocation,
                          tooltip: step != SimpleStep.chooseLocation
                              ? 'Return to location selection'
                              : null,
                        ),
                        AegisStepItem(
                          label: 'Scan & review',
                          enabled: hasScan && step != SimpleStep.scanAndReview,
                          tooltip: !hasScan
                              ? 'Select a location and start a scan first'
                              : (step == SimpleStep.recover
                                  ? 'Return to scan results'
                                  : null),
                        ),
                        AegisStepItem(
                          label: 'Recover',
                          enabled: hasRecover && step != SimpleStep.recover,
                          tooltip: !hasRecover
                              ? 'Select files and click Recover selected first'
                              : null,
                        ),
                      ],
                    ),
                  ),
                ),
                Expanded(
                  child: disableAnimations
                      ? _buildBody(step)
                      : AnimatedSwitcher(
                          duration: const Duration(milliseconds: 160),
                          transitionBuilder: (child, animation) =>
                              FadeTransition(opacity: animation, child: child),
                          child: KeyedSubtree(
                            key: ValueKey<SimpleStep>(step),
                            child: _buildBody(step),
                          ),
                        ),
                ),
              ],
            ),
            if (_showDiagnostics)
              Positioned(
                bottom: 24,
                right: 24,
                child: _DiagnosticsPanel(
                  onClose: () => setState(() => _showDiagnostics = false),
                ),
              ),
            if (startup.isFirstRun)
              Container(
                color: Colors.black.withValues(alpha: 0.45),
                child: WelcomeDialog(
                  onDismiss: ({bool doNotShowAgain = false}) {
                    ref.read(startupProvider.notifier).markWelcomeDismissed(
                          doNotShowAgain: doNotShowAgain,
                        );
                  },
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildBody(SimpleStep step) {
    switch (step) {
      case SimpleStep.chooseLocation:
        return const ChooseLocationView();
      case SimpleStep.scanAndReview:
        return const ScanningView();
      case SimpleStep.recover:
        return const DoneView();
    }
  }
}

class _DiagnosticsPanel extends ConsumerStatefulWidget {
  final VoidCallback onClose;

  const _DiagnosticsPanel({required this.onClose});

  @override
  ConsumerState<_DiagnosticsPanel> createState() => _DiagnosticsPanelState();
}

class _DiagnosticsPanelState extends ConsumerState<_DiagnosticsPanel> {
  Map<String, dynamic>? _trace;
  bool _loadingTrace = false;
  String? _traceError;
  String? _loadedRecId;

  Future<void> _fetchTrace(String recId) async {
    if (_loadingTrace) return;
    setState(() {
      _loadingTrace = true;
      _traceError = null;
      _loadedRecId = recId;
    });
    try {
      final api = ref.read(apiServiceProvider);
      final resp = await api.client.get('/api/recoveries/$recId/trace');
      if (!mounted) return;
      setState(() {
        _trace = resp.data is Map<String, dynamic>
            ? resp.data as Map<String, dynamic>
            : null;
        _loadingTrace = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _traceError = e.toString();
        _loadingTrace = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(sessionStateProvider);
    final recId = ref.watch(activeRecoveryIdProvider);
    final loc = ref.watch(selectedLocationProvider);
    final api = ref.watch(apiServiceProvider);

    if (recId != null && recId != _loadedRecId && !_loadingTrace) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _fetchTrace(recId);
      });
    }

    final openAttempts = (_trace?['open_attempts'] as List?) ?? const [];
    final firstOpen = openAttempts.isNotEmpty && openAttempts.first is Map
        ? Map<String, dynamic>.from(openAttempts.first as Map)
        : const <String, dynamic>{};
    final fsList = (_trace?['filesystems_detected'] as List?) ?? const [];
    final walkList = (_trace?['fs_walk'] as List?) ?? const [];
    final carveList = (_trace?['carve_ranges'] as List?) ?? const [];
    final sources = (_trace?['artifacts_by_source'] as Map?) ?? const {};
    final fallbacks = (_trace?['fallbacks'] as List?) ?? const [];

    return Container(
      width: 420,
      constraints: const BoxConstraints(maxHeight: 520),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: SimpleTheme.surfaceDark,
        borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
        border: Border.all(color: SimpleTheme.primaryDark, width: 1.5),
        boxShadow: const [
          BoxShadow(color: Colors.black54, blurRadius: 16, offset: Offset(0, 4)),
        ],
      ),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Row(
                  children: [
                    Icon(Icons.bug_report,
                        size: 16, color: SimpleTheme.primaryDark),
                    SizedBox(width: 6),
                    Text(
                      'SCAN TRACE & DIAGNOSTICS (Ctrl+Shift+D)',
                      style: TextStyle(
                        color: SimpleTheme.primaryDark,
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                        letterSpacing: 0.5,
                      ),
                    ),
                  ],
                ),
                Row(
                  children: [
                    if (recId != null)
                      IconButton(
                        tooltip: 'Refresh trace',
                        padding: EdgeInsets.zero,
                        constraints: const BoxConstraints(),
                        icon: const Icon(Icons.refresh,
                            size: 16, color: Colors.white70),
                        onPressed: () => _fetchTrace(recId),
                      ),
                    const SizedBox(width: 8),
                    GestureDetector(
                      onTap: widget.onClose,
                      child: const Icon(Icons.close,
                          size: 16, color: Colors.white70),
                    ),
                  ],
                ),
              ],
            ),
            const Divider(height: 16, color: SimpleTheme.borderDark),
            _diagRow('Backend URL', api.client.options.baseUrl),
            _diagRow('Active Recovery ID', recId ?? 'None'),
            _diagRow('Selected Location ID', loc?.id ?? 'None'),
            _diagRow('Session State', session.runtimeType.toString()),
            _diagRow('Demo Mode', DemoModeConfig.isDemo ? 'ACTIVE' : 'INACTIVE'),
            if (recId != null) ...[
              const Divider(height: 16, color: SimpleTheme.borderDark),
              if (_loadingTrace)
                const Text('Loading scan trace...',
                    style: TextStyle(color: Colors.white70, fontSize: 11))
              else if (_traceError != null)
                Text('Trace unavailable: $_traceError',
                    style:
                        const TextStyle(color: Colors.amber, fontSize: 11))
              else if (_trace != null) ...[
                _diagRow('Elevated', '${_trace!['elevated']}'),
                _diagRow('Outcome', '${_trace!['outcome']}'),
                _diagRow(
                  'Media Open',
                  openAttempts.isEmpty
                      ? 'None'
                      : '${firstOpen['path']} -> ${firstOpen['result']}'
                          '${firstOpen['windows_error_code'] != null ? ' (Win32 ${firstOpen['windows_error_code']})' : ''}',
                ),
                _diagRow(
                  'Partition / FS',
                  fsList.isEmpty
                      ? 'Unknown'
                      : fsList
                          .map((e) => '${e['fs_type']}@${e['start_byte']}')
                          .join(', '),
                ),
                if (walkList.isNotEmpty)
                  _diagRow(
                    'FS Walk',
                    walkList
                        .map((w) =>
                            'alloc=${w['allocated_nodes']} del=${w['deleted_nodes']} orphan=${w['orphan_nodes']}')
                        .join(' | '),
                  ),
                if (carveList.isNotEmpty)
                  _diagRow(
                    'Carve Ranges',
                    carveList
                        .map((c) =>
                            '${c['effective_mode']} ranges=${c['range_count']} bytes=${c['total_carve_bytes']}')
                        .join(' | '),
                  ),
                _diagRow(
                  'By Source',
                  'fs_del=${sources['fs_deleted'] ?? 0}, carved=${sources['carved'] ?? 0}, '
                      'fs_alloc=${sources['fs_allocated'] ?? 0}, os_list=${sources['os_listing'] ?? 0}',
                ),
                if (fallbacks.isNotEmpty)
                  _diagRow(
                    'Fallbacks',
                    fallbacks
                        .map((f) =>
                            '${f['from_step']}->${f['to_step']} (${f['reason']})')
                        .join('; '),
                  ),
                const SizedBox(height: 8),
                OutlinedButton.icon(
                  onPressed: () {
                    final pretty =
                        const JsonEncoder.withIndent('  ').convert(_trace);
                    Clipboard.setData(ClipboardData(text: pretty));
                  },
                  icon: const Icon(Icons.copy, size: 14),
                  label: const Text('Copy trace JSON',
                      style: TextStyle(fontSize: 11)),
                ),
              ],
            ],
          ],
        ),
      ),
    );
  }

  Widget _diagRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 120,
            child: Text(
              label,
              style:
                  const TextStyle(color: SimpleTheme.textMutedDark, fontSize: 11),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(
                color: Colors.white,
                fontSize: 11,
                fontFamily: AegisTokens.monoFontFamily,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
