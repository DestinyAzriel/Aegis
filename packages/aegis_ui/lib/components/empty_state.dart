import 'package:flutter/material.dart';
import '../theme/simple_theme.dart';
import 'buttons.dart';

/// Action descriptor for [AegisEmptyState] secondary or supplementary buttons.
@immutable
class AegisEmptyAction {
  final String label;
  final VoidCallback? onPressed;
  final bool isPrimary;

  const AegisEmptyAction({
    required this.label,
    this.onPressed,
    this.isPrimary = false,
  });
}

/// Shared empty state panel for Simple Mode and Professional Mode.
/// Used for "No recoverable files found", empty categories, or disconnected states.
class AegisEmptyState extends StatelessWidget {
  final IconData icon;
  final String title;
  final String message;
  final String? actionLabel;
  final VoidCallback? onAction;
  final List<AegisEmptyAction> actions;
  final bool isDark;

  const AegisEmptyState({
    super.key,
    required this.icon,
    required this.title,
    required this.message,
    this.actionLabel,
    this.onAction,
    this.actions = const [],
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final Color mutedColor =
        isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;
    final Color titleColor =
        isDark ? SimpleTheme.textPrimaryDark : SimpleTheme.textPrimaryLight;

    final List<AegisEmptyAction> effectiveActions = actions.isNotEmpty
        ? actions
        : ((actionLabel != null && onAction != null)
            ? [AegisEmptyAction(label: actionLabel!, onPressed: onAction)]
            : const []);

    return Center(
      child: SingleChildScrollView(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 500),
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(icon, size: 42, color: mutedColor),
                const SizedBox(height: 16),
                Text(
                  title,
                  style: SimpleTheme.sectionHeader(context, isDark: isDark)
                      .copyWith(color: titleColor),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 8),
                Text(
                  message,
                  style: SimpleTheme.bodyMuted(context, isDark: isDark),
                  textAlign: TextAlign.center,
                ),
                if (effectiveActions.isNotEmpty) ...[
                  const SizedBox(height: 20),
                  Wrap(
                    spacing: 10,
                    runSpacing: 10,
                    alignment: WrapAlignment.center,
                    children: [
                      for (final act in effectiveActions)
                        if (act.isPrimary)
                          AegisPrimaryButton(
                            label: act.label,
                            onPressed: act.onPressed,
                            isDark: isDark,
                          )
                        else
                          AegisSecondaryButton(
                            label: act.label,
                            onPressed: act.onPressed,
                            isDark: isDark,
                          ),
                    ],
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
