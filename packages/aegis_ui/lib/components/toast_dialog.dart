import 'package:flutter/material.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';
import 'buttons.dart';

/// Compact toast notification banner styled with v3 tokens.
class AegisToast extends StatelessWidget {
  final String message;
  final IconData? icon;
  final bool isError;
  final VoidCallback? onDismiss;
  final bool isDark;

  const AegisToast({
    super.key,
    required this.message,
    this.icon,
    this.isError = false,
    this.onDismiss,
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final Color bg =
        isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight;
    final Color border = isError
        ? (isDark ? SimpleTheme.dangerDark : SimpleTheme.dangerLight)
        : (isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight);
    final Color textPrimary =
        isDark ? SimpleTheme.textPrimaryDark : SimpleTheme.textPrimaryLight;

    return Material(
      color: Colors.transparent,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
          border: Border.all(color: border),
          boxShadow: AegisTokens.cardShadow,
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (icon != null) ...[
              Icon(
                icon,
                size: 16,
                color: isError
                    ? (isDark
                        ? SimpleTheme.dangerDark
                        : SimpleTheme.dangerLight)
                    : (isDark
                        ? SimpleTheme.primaryDark
                        : SimpleTheme.primaryLight),
              ),
              const SizedBox(width: 8),
            ],
            Flexible(
              child: Text(
                message,
                style: TextStyle(
                  fontFamily: SimpleTheme.fontFamily,
                  fontFamilyFallback: SimpleTheme.fontFallbacks,
                  fontSize: 13,
                  color: textPrimary,
                ),
              ),
            ),
            if (onDismiss != null) ...[
              const SizedBox(width: 8),
              IconButton(
                icon: const Icon(Icons.close, size: 15),
                onPressed: onDismiss,
                padding: EdgeInsets.zero,
                constraints: const BoxConstraints(minWidth: 24, minHeight: 24),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

/// Plain-language confirmation / detail dialog styled with v3 tokens.
class AegisDialog extends StatelessWidget {
  final String title;
  final Widget content;
  final String confirmLabel;
  final String? cancelLabel;
  final bool isDanger;
  final VoidCallback onConfirm;
  final VoidCallback? onCancel;
  final bool isDark;

  const AegisDialog({
    super.key,
    required this.title,
    required this.content,
    required this.confirmLabel,
    this.cancelLabel,
    this.isDanger = false,
    required this.onConfirm,
    this.onCancel,
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final Color bg =
        isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight;
    final Color border =
        isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight;

    return Dialog(
      backgroundColor: bg,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AegisTokens.radiusCard),
        side: BorderSide(color: border),
      ),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 440),
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                title,
                style: SimpleTheme.sectionHeader(context, isDark: isDark),
              ),
              const SizedBox(height: 12),
              content,
              const SizedBox(height: 20),
              Row(
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  if (cancelLabel != null) ...[
                    AegisSecondaryButton(
                      label: cancelLabel!,
                      onPressed: onCancel ?? () => Navigator.of(context).pop(),
                      isDark: isDark,
                    ),
                    const SizedBox(width: 10),
                  ],
                  AegisPrimaryButton(
                    label: confirmLabel,
                    isDanger: isDanger,
                    onPressed: onConfirm,
                    isDark: isDark,
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
