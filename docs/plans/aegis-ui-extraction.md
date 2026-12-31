# Architecture Plan: Aegis UI Component Extraction (`packages/aegis_ui`)

## Objective
Extract reusable visual foundation tokens, theme abstractions, widgets, and forensic design primitives from `aegis_forensic_desktop` into a standalone, pure Flutter package `packages/aegis_ui`.

## Target Architecture

```
packages/aegis_ui/
├── lib/
│   ├── aegis_ui.dart              # Single public export root
│   ├── theme/
│   │   ├── tokens.dart            # Raw colors, spacing, elevation, radii, typography tokens
│   │   ├── simple_theme.dart      # Light, dark, and high-contrast SimpleMode theme builders
│   │   └── forensic_theme.dart    # Dark forensic professional theme builder
│   ├── components/
│   │   ├── brand_mark.dart        # Aegis shield SVG/Canvas brand mark
│   │   ├── status_badge.dart      # Recoverability and health badges (intact, partial, warning)
│   │   ├── action_bar.dart        # Responsive sticky bottom action bar with layout breakpoints
│   │   ├── progress_ring.dart     # Circular progress indicator with custom painters
│   │   ├── step_indicator.dart    # 3-step progress bar (Choose -> Scan -> Recover)
│   │   ├── preview_panel.dart     # Expandable/slide-over file inspection panel
│   │   └── empty_state.dart       # Honest empty state presentation
│   └── utils/
│       ├── contrast_checker.dart  # WCAG AA (≥4.5) & AAA (≥7.0) verification helper
│       └── formatters.dart        # File size and tabular figures formatters
├── test/
│   ├── contrast_test.dart         # Automated contrast matrix for all theme token pairs
│   └── component_test.dart        # Golden & semantics tests for exported widgets
└── pubspec.yaml
```

## Progressive Disclosure Philosophy
- **One Engine, Two Audiences, One Design System:**
  Both Simple Mode and Professional/Forensic Mode share the exact same underlying recovery facade and core primitives.
  `packages/aegis_ui` ensures visual consistency across modes while maintaining strict separation of concerns.

## Migration Steps
1. Create `packages/aegis_ui/pubspec.yaml` with minimum Flutter SDK dependencies (`flutter`, `flutter_test`).
2. Move theme files and color tokens from `aegis_forensic_desktop/lib/theme/` to `packages/aegis_ui/lib/theme/`.
3. Add `aegis_ui: path: ../packages/aegis_ui` dependency in `aegis_forensic_desktop/pubspec.yaml`.
4. Re-export public components from `aegis_ui.dart`.
5. Run full test suite and verify `dart analyze` reports **0 issues**.
