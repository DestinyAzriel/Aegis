import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_fonts/google_fonts.dart';

import 'providers/pro_workspace_provider.dart';
import 'widgets/pro_shell.dart';
import 'widgets/simple_shell.dart';
import 'widgets/splash_screen.dart';
import 'providers/simple_recovery_providers.dart';
import 'providers/startup_provider.dart';
import 'services/window_geometry_service.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // CON-04: Strict offline guarantee — prevent runtime network font fetches
  GoogleFonts.config.allowRuntimeFetching = false;

  try {
    // Step 1: Initialize window geometry with work-area clamping, centering,
    // multi-monitor safety, and user geometry persistence.
    await WindowGeometryService.instance.initializeWindow();
  } catch (e) {
    debugPrint('WindowManager init error: $e');
  }

  runApp(const ProviderScope(child: AegisApp()));
}

class AegisApp extends ConsumerWidget {
  const AegisApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final mode = ref.watch(appModeProvider);
    final startup = ref.watch(startupProvider);
    final proVariant = ref.watch(proThemeVariantProvider);

    return MaterialApp(
      title: 'Aegis Recover',
      debugShowCheckedModeBanner: false,
      // Simple Mode starts on a LIGHT theme; Professional on DARK.
      theme: mode == AppMode.simple
          ? SimpleTheme.lightTheme
          : ForensicTheme.buildTheme(proVariant, density: AegisDensity.compact),
      home: startup.stage != StartupStage.ready
          ? AegisSplashScreen(
              stage: startup.stage,
              progress: startup.progress,
              statusText: startup.statusText,
              errorMessage: startup.errorMessage,
              onRetry: () => ref.read(startupProvider.notifier).runStartupSequence(),
            )
          : (mode == AppMode.simple
              ? const SimpleShell()
              : const ProShell()),
    );
  }
}
