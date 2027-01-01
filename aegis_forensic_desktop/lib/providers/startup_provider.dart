import 'dart:io';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../widgets/splash_screen.dart';
import 'simple_recovery_providers.dart';

class StartupState {
  final StartupStage stage;
  final double progress;
  final String statusText;
  final String? errorMessage;
  final bool isFirstRun;

  const StartupState({
    required this.stage,
    required this.progress,
    required this.statusText,
    this.errorMessage,
    this.isFirstRun = false,
  });

  StartupState copyWith({
    StartupStage? stage,
    double? progress,
    String? statusText,
    String? errorMessage,
    bool? isFirstRun,
  }) {
    return StartupState(
      stage: stage ?? this.stage,
      progress: progress ?? this.progress,
      statusText: statusText ?? this.statusText,
      errorMessage: errorMessage ?? this.errorMessage,
      isFirstRun: isFirstRun ?? this.isFirstRun,
    );
  }
}

class StartupNotifier extends StateNotifier<StartupState> {
  final Ref _ref;
  bool _disposed = false;

  StartupNotifier(this._ref, {bool? autoStart})
      : super(const StartupState(
          stage: StartupStage.starting,
          progress: 0.1,
          statusText: 'Starting Aegis...',
        )) {
    final shouldStart = autoStart ?? (!Platform.environment.containsKey('FLUTTER_TEST'));
    if (shouldStart) {
      runStartupSequence();
    }
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }

  Future<void> runStartupSequence() async {
    final stopwatch = Stopwatch()..start();

    try {
      if (_disposed) return;
      // Stage 1: Starting Aegis... (Load settings, theme, token)
      state = state.copyWith(
        stage: StartupStage.starting,
        progress: 0.25,
        statusText: 'Starting Aegis...',
      );
      await Future.delayed(const Duration(milliseconds: 700));
      if (_disposed) return;

      // Check first-run flag
      final home = Platform.environment['USERPROFILE'] ??
          Platform.environment['HOME'] ??
          '.';
      final markerFile = File('$home/.aegisrecover/.welcomed');
      final isFirstRun = !markerFile.existsSync();

      // Stage 2: Connecting to the Aegis service...
      state = state.copyWith(
        stage: StartupStage.connecting,
        progress: 0.50,
        statusText: 'Connecting to the Aegis service...',
      );

      final api = _ref.read(apiServiceProvider);
      bool isHealthy = false;
      for (int i = 0; i < 5; i++) {
        if (_disposed) return;
        try {
          final res = await api.client.get('/api/health');
          if (res.statusCode == 200) {
            isHealthy = true;
            break;
          }
        } catch (_) {
          await Future.delayed(const Duration(milliseconds: 200));
        }
      }

      if (_disposed) return;

      if (!isHealthy) {
        state = state.copyWith(
          stage: StartupStage.failed,
          errorMessage: 'Could not connect to the Aegis service.\nPlease ensure the Aegis background service is running.',
        );
        return;
      }

      await Future.delayed(const Duration(milliseconds: 700));
      if (_disposed) return;

      // Stage 3: Checking permissions...
      state = state.copyWith(
        stage: StartupStage.checkingPermissions,
        progress: 0.75,
        statusText: 'Checking permissions...',
      );
      await Future.delayed(const Duration(milliseconds: 700));
      if (_disposed) return;

      // Stage 4: Looking for drives...
      state = state.copyWith(
        stage: StartupStage.lookingForDrives,
        progress: 1.0,
        statusText: 'Looking for drives...',
      );

      try {
        final locRes = await api.client.get('/api/locations');
        if (locRes.statusCode == 200) {
          _ref.invalidate(locationsProvider);
        }
      } catch (_) {
        // Fallback to provider's natural load
      }

      if (_disposed) return;

      // Enforce a crisp ~2.8s splash display duration across all 4 startup stages
      final elapsed = stopwatch.elapsedMilliseconds;
      if (elapsed < 2800) {
        await Future.delayed(Duration(milliseconds: 2800 - elapsed));
      }

      if (_disposed) return;

      // Transition to ready
      state = state.copyWith(
        stage: StartupStage.ready,
        progress: 1.0,
        statusText: 'Ready',
        isFirstRun: isFirstRun,
      );
    } catch (e) {
      if (!_disposed) {
        state = state.copyWith(
          stage: StartupStage.failed,
          errorMessage: 'Startup failed: $e',
        );
      }
    }
  }

  void markWelcomeDismissed({bool doNotShowAgain = false}) {
    if (doNotShowAgain) {
      try {
        final home = Platform.environment['USERPROFILE'] ??
            Platform.environment['HOME'] ??
            '.';
        final markerFile = File('$home/.aegisrecover/.welcomed');
        if (!markerFile.parent.existsSync()) {
          markerFile.parent.createSync(recursive: true);
        }
        markerFile.writeAsStringSync('welcomed');
      } catch (_) {}
    }
    state = state.copyWith(isFirstRun: false);
  }
}

final startupProvider = StateNotifierProvider<StartupNotifier, StartupState>((ref) {
  return StartupNotifier(ref);
});
