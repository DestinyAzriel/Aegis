import 'package:flutter/material.dart';
import '../theme/simple_theme.dart';
import '../theme/tokens.dart';

/// Category entry for [AegisFilterPanel].
@immutable
class AegisFilterCategory {
  final String id;
  final String label;
  final IconData icon;
  final int count;

  const AegisFilterCategory({
    required this.id,
    required this.label,
    required this.icon,
    required this.count,
  });
}

/// Left-hand category & quality filter panel for Screen 2 (Scan & review).
class AegisFilterPanel extends StatelessWidget {
  final List<AegisFilterCategory> categories;
  final String selectedCategoryId;
  final ValueChanged<String> onCategorySelected;
  final bool onlyLikelyRecoverable;
  final ValueChanged<bool> onOnlyLikelyChanged;
  final bool hideDuplicatesAndFragments;
  final ValueChanged<bool> onHideDuplicatesChanged;
  final bool? showExistingFiles;
  final ValueChanged<bool>? onShowExistingChanged;
  final bool isDark;

  const AegisFilterPanel({
    super.key,
    required this.categories,
    required this.selectedCategoryId,
    required this.onCategorySelected,
    required this.onlyLikelyRecoverable,
    required this.onOnlyLikelyChanged,
    required this.hideDuplicatesAndFragments,
    required this.onHideDuplicatesChanged,
    this.showExistingFiles,
    this.onShowExistingChanged,
    this.isDark = false,
  });

  @override
  Widget build(BuildContext context) {
    final Color divider =
        isDark ? SimpleTheme.dividerDark : SimpleTheme.dividerLight;

    return SizedBox(
      width: 216,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final cat in categories)
            _CategoryTile(
              category: cat,
              selected: cat.id == selectedCategoryId,
              isDark: isDark,
              onTap: () => onCategorySelected(cat.id),
            ),
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 12),
            child: Divider(color: divider, height: 1),
          ),
          _FilterCheckbox(
            label: 'Only likely recoverable',
            value: onlyLikelyRecoverable,
            onChanged: onOnlyLikelyChanged,
            isDark: isDark,
          ),
          const SizedBox(height: 10),
          _FilterCheckbox(
            label: 'Hide duplicates and fragments',
            value: hideDuplicatesAndFragments,
            onChanged: onHideDuplicatesChanged,
            isDark: isDark,
          ),
          if (showExistingFiles != null && onShowExistingChanged != null) ...[
            const SizedBox(height: 10),
            _FilterCheckbox(
              label: 'Also show files that still exist',
              value: showExistingFiles!,
              onChanged: onShowExistingChanged!,
              isDark: isDark,
            ),
          ],
        ],
      ),
    );
  }
}

class _CategoryTile extends StatefulWidget {
  final AegisFilterCategory category;
  final bool selected;
  final bool isDark;
  final VoidCallback onTap;

  const _CategoryTile({
    required this.category,
    required this.selected,
    required this.isDark,
    required this.onTap,
  });

  @override
  State<_CategoryTile> createState() => _CategoryTileState();
}

class _CategoryTileState extends State<_CategoryTile> {
  bool _hovered = false;
  bool _focused = false;

  @override
  Widget build(BuildContext context) {
    final Color primary =
        widget.isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;
    final Color bg = widget.selected
        ? (widget.isDark ? SimpleTheme.surfaceDark : SimpleTheme.surfaceLight)
        : (_hovered
            ? (widget.isDark
                ? SimpleTheme.surfaceDark.withValues(alpha: 0.6)
                : SimpleTheme.surfaceLight.withValues(alpha: 0.7))
            : Colors.transparent);
    final Color border = widget.selected || _focused
        ? (widget.isDark ? SimpleTheme.borderDark : SimpleTheme.borderLight)
        : Colors.transparent;
    final Color textPrimary = widget.isDark
        ? SimpleTheme.textPrimaryDark
        : SimpleTheme.textPrimaryLight;
    final Color textMuted =
        widget.isDark ? SimpleTheme.textMutedDark : SimpleTheme.textMutedLight;

    return Semantics(
      button: true,
      selected: widget.selected,
      label: '${widget.category.label}, ${widget.category.count} files',
      child: FocusableActionDetector(
        onShowHoverHighlight: (v) => setState(() => _hovered = v),
        onShowFocusHighlight: (v) => setState(() => _focused = v),
        mouseCursor: SystemMouseCursors.click,
        actions: {
          ActivateIntent: CallbackAction<ActivateIntent>(
            onInvoke: (_) {
              widget.onTap();
              return null;
            },
          ),
        },
        child: GestureDetector(
          onTap: widget.onTap,
          child: Container(
            margin: const EdgeInsets.only(bottom: 2),
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
            decoration: BoxDecoration(
              color: bg,
              borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
              border: Border.all(
                color: _focused ? primary : border,
                width: _focused ? 2 : 1,
              ),
              boxShadow: widget.selected && !widget.isDark
                  ? AegisTokens.cardShadow
                  : null,
            ),
            child: Row(
              children: [
                Icon(
                  widget.category.icon,
                  size: 16,
                  color: widget.selected ? primary : textMuted,
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    widget.category.label,
                    style: TextStyle(
                      fontFamily: SimpleTheme.fontFamily,
                      fontFamilyFallback: SimpleTheme.fontFallbacks,
                      fontSize: 13.5,
                      fontWeight:
                          widget.selected ? FontWeight.w600 : FontWeight.w400,
                      color: widget.selected ? textPrimary : textMuted,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                Text(
                  _formatCount(widget.category.count),
                  style: SimpleTheme.tabularFigures(
                    fontSize: 12.5,
                    color: textMuted,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  String _formatCount(int n) {
    final s = n.toString();
    final buf = StringBuffer();
    for (int i = 0; i < s.length; i++) {
      if (i > 0 && (s.length - i) % 3 == 0) buf.write(',');
      buf.write(s[i]);
    }
    return buf.toString();
  }
}

class _FilterCheckbox extends StatelessWidget {
  final String label;
  final bool value;
  final ValueChanged<bool> onChanged;
  final bool isDark;

  const _FilterCheckbox({
    required this.label,
    required this.value,
    required this.onChanged,
    required this.isDark,
  });

  @override
  Widget build(BuildContext context) {
    final Color primary =
        isDark ? SimpleTheme.primaryDark : SimpleTheme.primaryLight;
    final Color textPrimary =
        isDark ? SimpleTheme.textPrimaryDark : SimpleTheme.textPrimaryLight;

    return InkWell(
      onTap: () => onChanged(!value),
      borderRadius: BorderRadius.circular(AegisTokens.radiusButton),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4, horizontal: 2),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SizedBox(
              width: 18,
              height: 18,
              child: Checkbox(
                value: value,
                onChanged: (v) => onChanged(v ?? false),
                activeColor: primary,
                materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(4),
                ),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                label,
                style: TextStyle(
                  fontFamily: SimpleTheme.fontFamily,
                  fontFamilyFallback: SimpleTheme.fontFallbacks,
                  fontSize: 13,
                  color: textPrimary,
                  height: 1.3,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
