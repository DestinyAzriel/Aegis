import 'package:flutter/foundation.dart';

/// Centralized demo mode configuration for AegisRecover.
///
/// In accordance with AGENTS.md and Step 1 of the Simple Mode specification:
/// - Demo mode can ONLY be enabled when explicitly passed via `--dart-define=AEGIS_DEMO=true`
/// - Release builds (`kReleaseMode == true` / `dart.vm.product`) can NEVER enable demo mode under any circumstances.
class DemoModeConfig {
  const DemoModeConfig._();

  /// Whether demo mode is currently active.
  /// Strictly false in all release builds.
  static const bool isDemo = !kReleaseMode && bool.fromEnvironment('AEGIS_DEMO', defaultValue: false);

  /// Helper for unit testing release build protection.
  @visibleForTesting
  static bool computeIsDemo({required bool isRelease, required bool dartDefineValue}) {
    if (isRelease) return false;
    return dartDefineValue;
  }
}
