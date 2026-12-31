import 'package:flutter/material.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Theme tone for the single-colour Aegis brand mark ("Cut A, floating bar").
enum AegisBrandVariant { light, dark, mono }

/// Single-colour "Cut A, floating bar" brand mark for Aegis Recover.
///
/// Exact geometry in `viewBox="4 7 56 54"` (two filled shapes, no strokes,
/// no clip paths):
/// - Body: `M6.875 58L23.53 12.59L39.38 9.62L57.125 58H46.474L32 18.53L17.526 58Z`
/// - Bar (> 24 px): `M25 41H39V47H25Z`
/// - Bar (<= 24 px small-size variant): `M27 40H37V47H27Z`
class AegisBrandMark extends StatelessWidget {
  final double size;
  final AegisBrandVariant variant;
  final String? semanticsLabel;

  /// Optional override ink colour when [variant] is [AegisBrandVariant.mono].
  final Color? monoColor;

  // Legacy compat shims
  final bool? isDark;
  final double? width;
  final double? height;

  const AegisBrandMark({
    super.key,
    this.size = 32,
    this.variant = AegisBrandVariant.light,
    this.semanticsLabel = 'Aegis Recover logo',
    this.monoColor,
    this.isDark,
    this.width,
    this.height,
  });

  double get _effectiveHeight => height ?? size;

  AegisBrandVariant get _effectiveVariant {
    if (isDark == true) return AegisBrandVariant.dark;
    return variant;
  }

  /// Aspect ratio of viewBox `4 7 56 54` -> 56 / 54.
  double get _effectiveWidth => width ?? (_effectiveHeight * 56.0 / 54.0);

  @override
  Widget build(BuildContext context) {
    final double h = _effectiveHeight;
    final double w = _effectiveWidth;
    final bool useSmall = h <= 24.0;

    final Widget mark = SizedBox(
      width: w,
      height: h,
      child: CustomPaint(
        painter: AegisBrandMarkPainter(
          variant: _effectiveVariant,
          useSmallVariant: useSmall,
          monoColor: monoColor,
        ),
      ),
    );

    if (semanticsLabel != null) {
      return Semantics(label: semanticsLabel, child: mark);
    }
    return mark;
  }
}

/// CustomPainter that renders the single-colour Cut A, floating bar mark.
class AegisBrandMarkPainter extends CustomPainter {
  final AegisBrandVariant variant;
  final bool useSmallVariant;
  final Color? monoColor;

  const AegisBrandMarkPainter({
    required this.variant,
    this.useSmallVariant = false,
    this.monoColor,
  });

  Color get _inkColor {
    switch (variant) {
      case AegisBrandVariant.light:
        return AegisTokens.brandNavy;
      case AegisBrandVariant.dark:
        return AegisTokens.brandNavyDark;
      case AegisBrandVariant.mono:
        return monoColor ?? AegisTokens.brandNavy;
    }
  }

  @override
  void paint(Canvas canvas, Size size) {
    final double sx = size.width / 56.0;
    final double sy = size.height / 54.0;
    final bool snap = size.height <= 24.0;

    double tx(double x) => (x - 4.0) * sx;
    double ty(double y) => (y - 7.0) * sy;

    final Paint paint = Paint()
      ..color = _inkColor
      ..style = PaintingStyle.fill
      ..isAntiAlias = true;

    // Body: M6.875 58L23.53 12.59L39.38 9.62L57.125 58H46.474L32 18.53L17.526 58Z
    final Path body = Path()
      ..moveTo(tx(6.875), ty(58))
      ..lineTo(tx(23.53), ty(12.59))
      ..lineTo(tx(39.38), ty(9.62))
      ..lineTo(tx(57.125), ty(58))
      ..lineTo(tx(46.474), ty(58))
      ..lineTo(tx(32), ty(18.53))
      ..lineTo(tx(17.526), ty(58))
      ..close();

    // Floating bar:
    // Default (> 24 px): M25 41H39V47H25Z
    // Small (<= 24 px):  M27 40H37V47H27Z
    final double bx1 = useSmallVariant ? tx(27) : tx(25);
    final double bx2 = useSmallVariant ? tx(37) : tx(39);
    final double by1 = useSmallVariant ? ty(40) : ty(41);
    final double by2 = ty(47);

    final Rect barRect = snap
        ? Rect.fromLTRB(
            bx1.roundToDouble(),
            by1.roundToDouble(),
            bx2.roundToDouble(),
            by2.roundToDouble(),
          )
        : Rect.fromLTRB(bx1, by1, bx2, by2);

    canvas.drawPath(body, paint);
    canvas.drawRect(barRect, paint);
  }

  @override
  bool shouldRepaint(covariant AegisBrandMarkPainter old) =>
      old.variant != variant ||
      old.useSmallVariant != useSmallVariant ||
      old.monoColor != monoColor;
}

/// Horizontal brand lockup.
///
/// - App header (default): 24–28 px mark + "Aegis Recover" (15/600), 10–12 px gap.
/// - Full brand lockup (`showSubtitle: true`): mark + "Aegis" (IBM Plex Sans 600,
///   -0.01em, ~0.55 × mark height) + "DATA RECOVERY" (IBM Plex Sans 500, +0.3em).
class AegisBrandLockup extends StatelessWidget {
  final bool isDark;
  final double height;
  final double fontSize;
  final bool showSubtitle;
  final double gap;

  const AegisBrandLockup({
    super.key,
    this.isDark = false,
    this.height = 24,
    this.fontSize = 15,
    this.showSubtitle = false,
    this.gap = 10,
  });

  @override
  Widget build(BuildContext context) {
    final AegisBrandVariant v =
        isDark ? AegisBrandVariant.dark : AegisBrandVariant.light;
    final Color titleColor =
        isDark ? SimpleTheme.textPrimaryDark : SimpleTheme.textPrimaryLight;
    final Color mutedColor =
        isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;

    return LayoutBuilder(
      builder: (context, constraints) {
        final Text label = Text(
          'Aegis Recover',
          overflow: TextOverflow.ellipsis,
          maxLines: 1,
          style: TextStyle(
            fontFamily: SimpleTheme.fontFamily,
            fontFamilyFallback: SimpleTheme.fontFallbacks,
            fontSize: fontSize,
            fontWeight: FontWeight.w600,
            color: titleColor,
            letterSpacing: -0.15,
            height: 1.0,
          ),
        );
        return Row(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            AegisBrandMark(
              size: height,
              variant: v,
              semanticsLabel: 'Aegis Recover logo',
            ),
            SizedBox(width: gap),
            if (!showSubtitle)
              (constraints.hasBoundedWidth ? Flexible(child: label) : label)
            else
              Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Aegis',
                    style: TextStyle(
                      fontFamily: 'IBMPlexSans',
                      fontFamilyFallback: SimpleTheme.fontFallbacks,
                      fontSize: height * 0.55,
                      fontWeight: FontWeight.w600,
                      color: titleColor,
                      letterSpacing: -0.01 * (height * 0.55),
                      height: 1.05,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    'DATA RECOVERY',
                    style: TextStyle(
                      fontFamily: 'IBMPlexSans',
                      fontFamilyFallback: SimpleTheme.fontFallbacks,
                      fontSize: (height * 0.22).clamp(9.0, 14.0),
                      fontWeight: FontWeight.w500,
                      color: mutedColor,
                      letterSpacing: 0.3 * (height * 0.22).clamp(9.0, 14.0),
                      height: 1.1,
                    ),
                  ),
                ],
              ),
          ],
        );
      },
    );
  }
}
