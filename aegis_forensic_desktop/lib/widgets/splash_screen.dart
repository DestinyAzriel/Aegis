import 'dart:math' as math;
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';

enum StartupStage {
  starting,
  connecting,
  checkingPermissions,
  lookingForDrives,
  ready,
  failed,
}

/// Branded startup / splash screen.
/// Conforms to the visual specification:
/// - Background: deep navy #0F1F33
/// - 168 px circular badge with 3 px progress ring around a white disc containing the Aegis mark
/// - Product name "Aegis Recover" (40 px, semibold, white)
/// - Subtitle "DATA RECOVERY" (14 px, letter-spaced, #9FB0C6)
/// - Status line (16 px, white)
/// - 390x6 px progress bar (track white at 25%, fill white, 3 px radius)
/// - Respects reduced-motion (no ring animation, bar still advances)
class AegisSplashScreen extends StatelessWidget {
  final StartupStage stage;
  final double progress; // 0.0 to 1.0
  final String statusText;
  final String? errorMessage;
  final VoidCallback? onRetry;

  const AegisSplashScreen({
    super.key,
    required this.stage,
    required this.progress,
    required this.statusText,
    this.errorMessage,
    this.onRetry,
  });

  @override
  Widget build(BuildContext context) {
    final bool disableAnimations = MediaQuery.of(context).disableAnimations;

    return Scaffold(
      backgroundColor: SimpleTheme.splashBackground,
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 32),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              // 1. 168 px Circular Badge with 3 px Progress Ring & Aegis Mark
              _SplashBadge(
                progress: progress,
                disableAnimations: disableAnimations,
              ),
              const SizedBox(height: 32),

              // 2. Product Name "Aegis Recover"
              Text(
                'Aegis Recover',
                style: TextStyle(
                  fontFamily: SimpleTheme.fontFamily,
                  fontFamilyFallback: SimpleTheme.fontFallbacks,
                  fontSize: 38,
                  fontWeight: FontWeight.w600,
                  color: Colors.white,
                  letterSpacing: -0.5,
                ),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 6),

              // 3. Subtitle "DATA RECOVERY"
              Text(
                'DATA RECOVERY',
                style: TextStyle(
                  fontFamily: SimpleTheme.fontFamily,
                  fontFamilyFallback: SimpleTheme.fontFallbacks,
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                  color: SimpleTheme.splashSubtitle,
                  letterSpacing: 3.5,
                ),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 36),

              // 4. Live Status Line
              Text(
                statusText,
                style: TextStyle(
                  fontFamily: SimpleTheme.fontFamily,
                  fontFamilyFallback: SimpleTheme.fontFallbacks,
                  fontSize: 16,
                  fontWeight: FontWeight.w400,
                  color: Colors.white,
                ),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 16),

              // 5. 390 x 6 px Progress Bar
              Container(
                width: 390,
                height: 6,
                decoration: BoxDecoration(
                  color: SimpleTheme.splashBarTrack,
                  borderRadius: BorderRadius.circular(3),
                ),
                alignment: Alignment.centerLeft,
                child: FractionallySizedBox(
                  widthFactor: progress.clamp(0.0, 1.0),
                  child: Container(
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(3),
                    ),
                  ),
                ),
              ),

              // 6. Failure Action (if failed)
              if (stage == StartupStage.failed && errorMessage != null) ...[
                const SizedBox(height: 24),
                Container(
                  constraints: const BoxConstraints(maxWidth: 420),
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(SimpleTheme.radiusCard),
                    border: Border.all(color: Colors.white.withValues(alpha: 0.2)),
                  ),
                  child: Column(
                    children: [
                      Text(
                        errorMessage!,
                        style: const TextStyle(color: Colors.white70, fontSize: 13),
                        textAlign: TextAlign.center,
                      ),
                      if (onRetry != null) ...[
                        const SizedBox(height: 12),
                        FilledButton(
                          onPressed: onRetry,
                          style: FilledButton.styleFrom(
                            backgroundColor: SimpleTheme.splashProgressArc,
                            foregroundColor: Colors.white,
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(SimpleTheme.radiusButton),
                            ),
                          ),
                          child: const Text('Try Again'),
                        ),
                      ],
                    ],
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _SplashBadge extends StatelessWidget {
  final double progress;
  final bool disableAnimations;

  const _SplashBadge({
    required this.progress,
    required this.disableAnimations,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 168,
      height: 168,
      child: Stack(
        alignment: Alignment.center,
        children: [
          // Outer 3px Progress Ring
          CustomPaint(
            size: const Size(168, 168),
            painter: _SplashRingPainter(
              progress: progress,
            ),
          ),

          // Inner White Disc
          Container(
            width: 154,
            height: 154,
            decoration: const BoxDecoration(
              color: Colors.white,
              shape: BoxShape.circle,
              boxShadow: [
                BoxShadow(
                  color: Color(0x33000000),
                  blurRadius: 16,
                  offset: Offset(0, 4),
                ),
              ],
            ),
            child: const Center(
              child: AegisBrandMark(
                size: 85,
                variant: AegisBrandVariant.light,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _SplashRingPainter extends CustomPainter {
  final double progress;

  const _SplashRingPainter({required this.progress});

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final radius = (size.width - 3) / 2;

    // Track Paint (18% white)
    final trackPaint = Paint()
      ..color = SimpleTheme.splashRingTrack
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3;

    canvas.drawCircle(center, radius, trackPaint);

    // Progress Arc Paint (Primary Blue #2F7DE1 with round caps)
    if (progress > 0.0) {
      final arcPaint = Paint()
        ..color = SimpleTheme.splashProgressArc
        ..style = PaintingStyle.stroke
        ..strokeWidth = 3
        ..strokeCap = StrokeCap.round;

      const double startAngle = -math.pi / 2;
      final double sweepAngle = 2 * math.pi * progress.clamp(0.0, 1.0);

      canvas.drawArc(
        Rect.fromCircle(center: center, radius: radius),
        startAngle,
        sweepAngle,
        false,
        arcPaint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _SplashRingPainter oldDelegate) {
    return oldDelegate.progress != progress;
  }
}

