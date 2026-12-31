import 'package:flutter/material.dart';
import '../theme/tokens.dart';

/// Docked or slide-over inspection panel container.
class AegisPreviewPanel extends StatelessWidget {
  final String title;
  final Widget child;
  final VoidCallback? onClose;
  final AegisColorTokens? tokens;

  const AegisPreviewPanel({
    super.key,
    required this.title,
    required this.child,
    this.onClose,
    this.tokens,
  });

  @override
  Widget build(BuildContext context) {
    final t = tokens ?? AegisTokens.professionalDark;
    return Container(
      decoration: BoxDecoration(
        color: t.panel,
        border: Border(
          left: BorderSide(color: t.border, width: AegisTokens.borderWidth),
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            decoration: BoxDecoration(
              border: Border(
                bottom: BorderSide(
                  color: t.border,
                  width: AegisTokens.borderWidth,
                ),
              ),
            ),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    title,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontFamily: AegisTokens.uiFontFamily,
                      fontFamilyFallback: AegisTokens.uiFontFallbacks,
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                      color: t.textPrimary,
                    ),
                  ),
                ),
                if (onClose != null)
                  IconButton(
                    icon: Icon(Icons.close, size: 16, color: t.textMuted),
                    onPressed: onClose,
                    tooltip: 'Close preview',
                    padding: EdgeInsets.zero,
                    constraints: const BoxConstraints(
                      minWidth: 28,
                      minHeight: 28,
                    ),
                  ),
              ],
            ),
          ),
          Expanded(child: child),
        ],
      ),
    );
  }
}
