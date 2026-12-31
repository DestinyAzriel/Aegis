import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/services.dart';

/// First-run onboarding / reassurance welcome panel.
/// Keyboard accessible (Space toggles checkbox, Enter activates "Got it").
class WelcomeDialog extends StatefulWidget {
  final void Function({bool doNotShowAgain}) onDismiss;

  const WelcomeDialog({super.key, required this.onDismiss});

  @override
  State<WelcomeDialog> createState() => _WelcomeDialogState();
}

class _WelcomeDialogState extends State<WelcomeDialog> {
  bool _doNotShowAgain = true;
  final FocusNode _buttonFocus = FocusNode();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _buttonFocus.requestFocus();
    });
  }

  @override
  void dispose() {
    _buttonFocus.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Center(
      child: Material(
        color: Colors.transparent,
        child: Container(
          width: 480,
          padding: const EdgeInsets.all(32),
          decoration: BoxDecoration(
            color: isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight,
            borderRadius: BorderRadius.circular(SimpleTheme.radiusCard * 2),
            border: Border.all(
              color: isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight,
              width: 1,
            ),
            boxShadow: const [
              BoxShadow(
                color: Color(0x26000000),
                blurRadius: 24,
                offset: Offset(0, 8),
              ),
            ],
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Header with Brand Mark
              Row(
                children: [
                  const AegisBrandMark(width: 32, height: 36),
                  const SizedBox(width: 12),
                  Text(
                    'Welcome to Aegis Recover',
                    style: SimpleTheme.sectionHeader(context, isDark: isDark),
                  ),
                ],
              ),
              const SizedBox(height: 20),

              // Reassurance list (Spec: 3 short lines)
              _buildBullet(
                context,
                icon: Icons.shield_outlined,
                title: 'Safe by design',
                description: 'Aegis only reads your drives and never changes them.',
                isDark: isDark,
              ),
              const SizedBox(height: 14),
              _buildBullet(
                context,
                icon: Icons.search_rounded,
                title: 'Easy 3-step recovery',
                description: 'Pick a place and what you are looking for.',
                isDark: isDark,
              ),
              const SizedBox(height: 14),
              _buildBullet(
                context,
                icon: Icons.visibility_outlined,
                title: 'Know before you restore',
                description: 'Preview files before you recover them.',
                isDark: isDark,
              ),
              const SizedBox(height: 24),

              // Bottom Actions: "Do not show again" + "Got it"
              Row(
                children: [
                  InkWell(
                    onTap: () => setState(() => _doNotShowAgain = !_doNotShowAgain),
                    borderRadius: BorderRadius.circular(SimpleTheme.radiusButton),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 4, horizontal: 4),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          SizedBox(
                            width: 18,
                            height: 18,
                            child: Checkbox(
                              value: _doNotShowAgain,
                              onChanged: (v) => setState(() => _doNotShowAgain = v ?? true),
                              activeColor: SimpleTheme.primaryLight,
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(2),
                              ),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Text(
                            'Do not show again',
                            style: SimpleTheme.caption(context, isDark: isDark),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const Spacer(),
                  KeyboardListener(
                    focusNode: FocusNode(),
                    onKeyEvent: (event) {
                      if (event is KeyDownEvent &&
                          (event.logicalKey == LogicalKeyboardKey.enter ||
                              event.logicalKey == LogicalKeyboardKey.numpadEnter)) {
                        widget.onDismiss(doNotShowAgain: _doNotShowAgain);
                      }
                    },
                    child: FilledButton(
                      focusNode: _buttonFocus,
                      onPressed: () => widget.onDismiss(doNotShowAgain: _doNotShowAgain),
                      style: FilledButton.styleFrom(
                        backgroundColor: SimpleTheme.primaryLight,
                        foregroundColor: Colors.white,
                        padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(SimpleTheme.radiusButton),
                        ),
                      ),
                      child: const Text('Got it', style: TextStyle(fontWeight: FontWeight.w600)),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildBullet(
    BuildContext context, {
    required IconData icon,
    required String title,
    required String description,
    required bool isDark,
  }) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Container(
          padding: const EdgeInsets.all(6),
          decoration: BoxDecoration(
            color: (isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight).withValues(alpha: 0.1),
            borderRadius: BorderRadius.circular(SimpleTheme.radiusButton),
          ),
          child: Icon(icon, size: 18, color: SimpleTheme.primaryLight),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                style: TextStyle(
                  fontFamily: SimpleTheme.fontFamily,
                  fontFamilyFallback: SimpleTheme.fontFallbacks,
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: isDark ? SimpleTheme.textPrimaryDark : SimpleTheme.textPrimaryLight,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                description,
                style: SimpleTheme.bodyMuted(context, isDark: isDark),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
