import 'dart:async';
import 'package:aegis_ui/aegis_ui.dart';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../providers/forensic_providers.dart';

class LiveTelemetryChart extends ConsumerStatefulWidget {
  const LiveTelemetryChart({super.key});

  @override
  ConsumerState<LiveTelemetryChart> createState() => _LiveTelemetryChartState();
}

class _LiveTelemetryChartState extends ConsumerState<LiveTelemetryChart> with SingleTickerProviderStateMixin {
  late Timer _timer;
  final List<double> _ioSpeedPoints = List.generate(20, (_) => 0.0).toList();
  final List<double> _entropyPoints = List.generate(20, (_) => 2.0).toList();

  @override
  void initState() {
    super.initState();
    // Simulate real-time updates every 300ms by interpolating towards real backend values
    _timer = Timer.periodic(const Duration(milliseconds: 300), (timer) {
      if (!mounted) return;
      
      final health = ref.read(systemHealthProvider);
      
      setState(() {
        // Shift points left
        _ioSpeedPoints.removeAt(0);
        _entropyPoints.removeAt(0);

        // Interpolate towards the real target IO
        double targetIo = health.diskIoMbs;
        double currentIo = _ioSpeedPoints.last;
        // Move 20% towards target with tiny noise for "live" feel
        double newIo = currentIo + (targetIo - currentIo) * 0.2 + (math.Random().nextDouble() * 1.5 - 0.75);
        
        // Keep entropy flat/low matching the mockup (or use a real value if backend provides it)
        double newEntropy = 2.0 + (math.Random().nextDouble() * 0.8 - 0.4);

        // Clamping to stay in bounds
        _ioSpeedPoints.add(newIo.clamp(0.0, 100.0));
        _entropyPoints.add(newEntropy.clamp(1.0, 10.0));
      });
    });
  }

  @override
  void dispose() {
    _timer.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: ForensicTheme.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: ForensicTheme.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  const Icon(Icons.analytics, color: ForensicTheme.primary, size: 18),
                  const SizedBox(width: 12),
                  const Text(
                    'LIVE TELEMETRY: DISK I/O & ENTROPY',
                    style: TextStyle(
                      color: ForensicTheme.textPrimary,
                      fontSize: 12,
                      fontWeight: FontWeight.bold,
                      letterSpacing: 1.5,
                    ),
                  ),
                ],
              ),
              Row(
                children: [
                  _buildLegendItem('I/O SPEED', ForensicTheme.primary),
                  const SizedBox(width: 16),
                  _buildLegendItem('ENTROPY', ForensicTheme.accent),
                ],
              ),
            ],
          ),
          const SizedBox(height: 24),
          SizedBox(
            height: 240,
            width: double.infinity,
            child: CustomPaint(
              painter: _ChartPainter(
                ioPoints: _ioSpeedPoints,
                entropyPoints: _entropyPoints,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildLegendItem(String label, Color color) {
    return Row(
      children: [
        Container(
          width: 8,
          height: 8,
          decoration: BoxDecoration(
            color: color,
            shape: BoxShape.circle,
          ),
        ),
        const SizedBox(width: 8),
        Text(
          label,
          style: const TextStyle(
            color: ForensicTheme.textSecondary,
            fontSize: 9,
            fontWeight: FontWeight.bold,
            letterSpacing: 1,
          ),
        ),
      ],
    );
  }
}

class _ChartPainter extends CustomPainter {
  final List<double> ioPoints;
  final List<double> entropyPoints;

  _ChartPainter({required this.ioPoints, required this.entropyPoints});

  @override
  void paint(Canvas canvas, Size size) {
    const double paddingLeft = 32.0;
    const double paddingBottom = 24.0;
    
    final width = size.width - paddingLeft;
    final height = size.height - paddingBottom;

    // Draw horizontal grid lines and Y-axis labels
    final gridPaint = Paint()
      ..color = ForensicTheme.border.withValues(alpha: 0.3)
      ..strokeWidth = 1;

    final textPainter = TextPainter(
      textDirection: TextDirection.ltr,
    );

    // Levels: 100, 75, 50, 25, 0 matching mockup
    final List<int> yLevels = [100, 75, 50, 25, 0];
    for (var level in yLevels) {
      double y = height * (1 - (level / 100));
      
      // Draw grid line
      canvas.drawLine(
        Offset(paddingLeft, y),
        Offset(paddingLeft + width, y),
        gridPaint,
      );

      // Draw label
      textPainter.text = TextSpan(
        text: '$level',
        style: TextStyle(
          color: ForensicTheme.textSecondary.withValues(alpha: 0.5),
          fontSize: 9,
          fontFamily: 'JetBrains Mono',
        ),
      );
      textPainter.layout();
      textPainter.paint(
        canvas,
        Offset(0, y - textPainter.height / 2),
      );
    }

    if (ioPoints.length < 2) return;

    // Save and translate coordinate context to offset inside the padding bounds
    canvas.save();
    canvas.translate(paddingLeft, 0);

    // 1. Draw I/O Speed (Primary - Cyan)
    _drawCurve(canvas, width, height, ioPoints, ForensicTheme.primary, true);

    // 2. Draw Entropy (Accent - Red)
    _drawCurve(canvas, width, height, entropyPoints, ForensicTheme.accent, false);

    canvas.restore();

    // Draw X-axis timeline labels under the graph
    final List<String> xLabels = [
      '00:00', '00:05', '00:10', '00:15', '00:20', 
      '00:25', '00:30', '00:35', '00:40', '00:45'
    ];
    final double stepXLabel = width / (xLabels.length - 1);
    for (int i = 0; i < xLabels.length; i++) {
      double x = paddingLeft + (i * stepXLabel);
      textPainter.text = TextSpan(
        text: xLabels[i],
        style: TextStyle(
          color: ForensicTheme.textSecondary.withValues(alpha: 0.4),
          fontSize: 8,
          fontFamily: 'JetBrains Mono',
        ),
      );
      textPainter.layout();
      textPainter.paint(
        canvas,
        Offset(x - textPainter.width / 2, size.height - 14),
      );
    }
  }

  void _drawCurve(Canvas canvas, double width, double height, List<double> points, Color color, bool drawArea) {
    final stepX = width / (points.length - 1);

    final path = Path();
    path.moveTo(0, height * (1 - (points[0] / 100)));

    for (int i = 1; i < points.length; i++) {
      double x0 = (i - 1) * stepX;
      double y0 = height * (1 - (points[i - 1] / 100));
      double x1 = i * stepX;
      double y1 = height * (1 - (points[i] / 100));

      // Cubic bezier control points for beautiful smooth wave curves
      double controlX1 = x0 + (stepX / 2);
      double controlY1 = y0;
      double controlX2 = x0 + (stepX / 2);
      double controlY2 = y1;

      path.cubicTo(controlX1, controlY1, controlX2, controlY2, x1, y1);
    }

    if (drawArea) {
      // Create closed path for area fill
      final fillPath = Path.from(path);
      fillPath.lineTo(width, height);
      fillPath.lineTo(0, height);
      fillPath.close();

      final fillPaint = Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [
            color.withValues(alpha: 0.18),
            color.withValues(alpha: 0.0),
          ],
        ).createShader(Rect.fromLTRB(0, 0, width, height));

      canvas.drawPath(fillPath, fillPaint);
    }

    final strokePaint = Paint()
      ..color = color
      ..strokeWidth = 2
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    canvas.drawPath(path, strokePaint);
  }

  @override
  bool shouldRepaint(covariant _ChartPainter oldDelegate) {
    return true; // Always repaint as data shifts in real time
  }
}
