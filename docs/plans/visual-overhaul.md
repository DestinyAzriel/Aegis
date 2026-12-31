# AegisRecover Visual Overhaul Plan (v3 Mockups)

**Status:** Approved for execution  
**Target Resolution:** 1280x800 (minimum 960x600)  
**Design System:** `packages/aegis_ui` (single source of truth for Simple Mode & Professional Mode)

---

## 1. Scope & Objectives

Rebuild the visual layer and Simple Mode to match the v3 mockups (`Choose`, `Scan and review`, `Recover`, plus File Shield brand mark), while upgrading Professional Mode to use the v3 dark token set and shared `aegis_ui` controls.

### Key Architectural Changes
1. **3-Step Simple Mode:** Merge old `Scan` and `Results` screens into a unified **Scan & review** screen. Steps are: `1 Choose` -> `2 Scan & review` -> `3 Recover`.
2. **Automatic Scan Motion:** Remove the Quick/Deep chooser. `POST /api/recoveries` runs filesystem-aware + quick carve, then deep carve automatically, emitting stage events and publishing results incrementally so users can browse and recover while the scan runs.
3. **Custom Window Chrome:** `window_manager` with `TitleBarStyle.hidden` and a unified 56 px top bar containing: left brand lockup (`22-24 px` mark + `"Aegis Recover"` 15/600), centre 3-step `AegisStepper`, right `Simple | Professional` `AegisSegmentedControl` + Windows-style min/max/close buttons.
4. **Single Source of Truth:** All tokens, themes, and components live in `packages/aegis_ui`. Zero hard-coded colours, radii, or magic strings in views.

---

## 2. Inventory & Clean-Up Plan

### Files to DELETE (no parallel old/new code)
- `aegis_forensic_desktop/lib/views/simple/results_view.dart` (merged into `scan_and_review_view.dart`)
- Old `_TopBar`, `_ModeToggle`, `_ToggleTab`, `_StepStrip`, `_StepLabel` inside `aegis_forensic_desktop/lib/widgets/simple_shell.dart` (replaced by unified 56 px `AegisWindowBar` + `AegisStepper` + `AegisSegmentedControl`)
- Old `packages/aegis_ui/lib/components/action_bar.dart` & `step_indicator.dart` & `preview_panel.dart` (replaced by v3 `AegisActionBar`, `AegisStepper`, `AegisPreviewDrawer`)

### Files to MODIFY
- `packages/aegis_ui/lib/theme/tokens.dart` — v3 Light, Dark, High-Contrast tokens, radii (12/8/10/10/8), 4 px spacing grid, heights (56/72/76/40/44), card shadow
- `packages/aegis_ui/lib/theme/simple_theme.dart` — v3 Material 3 ThemeData overrides, `Segoe UI Variable` -> `Segoe UI` -> `IBMPlexSans` typography scale (30/600, 16/600, 14, 12-13, 11/600, tabular figures)
- `packages/aegis_ui/lib/components/brand_mark.dart` — `AegisBrandLockup` updated to 22-24 px mark + 15/600 `"Aegis Recover"`
- `packages/aegis_ui/lib/components/empty_state.dart` — updated to v3 tokens & Lucide icons
- `aegis_forensic_desktop/pubspec.yaml` — register bundled `IBMPlexSans` fonts in `flutter.fonts`
- `aegis_forensic_desktop/lib/services/window_geometry_service.dart` — `TitleBarStyle.hidden`, background `#F3F5F8`
- `aegis_forensic_desktop/lib/widgets/splash_screen.dart` — v3 tokens & lockup
- `aegis_forensic_desktop/lib/widgets/simple_shell.dart` — unified 56 px title bar + 3-step routing
- `aegis_forensic_desktop/lib/widgets/pro_shell.dart` — apply `AegisTokens.professionalDark` (non-pure-black), `AegisSegmentedControl`, `AegisPrimaryButton`/`AegisSecondaryButton`, monospace only for hashes/offsets/paths/hex
- `aegis_forensic_desktop/lib/providers/simple_recovery_providers.dart` & `session_state.dart` — 3-step `SimpleStep` (`chooseLocation`, `scanAndReview`, `recover`), live filter/category state, save/reopen scan state
- `aegis_forensic_desktop/lib/models/simple_recovery_models.dart` — `opens_correctly`, `is_duplicate`, `is_fragment`, `filesystem`, `drive_type`, `used_bytes`, `free_bytes`, `trim_enabled`
- `aegis_forensic_desktop/lib/views/simple/choose_location_view.dart` — v3 Choose screen
- `aegis_forensic_desktop/lib/views/simple/scanning_view.dart` -> refactored/renamed to `scan_and_review_view.dart`
- `aegis_forensic_desktop/lib/views/simple/done_view.dart` -> refactored to `recover_summary_view.dart`
- `src/service/simple_recovery_api.py` & `src/service/server.py` — automatic scan motion, `opens_correctly` independent decoder check, duplicate/fragment flags, filter query params, save/reopen scan endpoints, locations metadata, disk image support, lifespan/datetime fixes
- `docs/DEPENDENCIES.md`, `CHANGELOG.md`, `docs/FRONTEND.md`, `docs/FRONTEND_STATUS.md`, `docs/WIRING_AUDIT.md`, `docs/FLOW.md`, `docs/BRAND.md`, `docs/TRUTH_MATRIX.md`

### Files to CREATE in `packages/aegis_ui/lib/components/`
1. `stepper.dart` (`AegisStepper`)
2. `segmented_control.dart` (`AegisSegmentedControl`)
3. `buttons.dart` (`AegisPrimaryButton`, `AegisSecondaryButton`, `AegisCTAButton`)
4. `chip.dart` (`AegisChip` — neutral, primary, success, warning)
5. `card.dart` (`AegisCard` — 12 px radius, 1 px border, v3 shadow)
6. `drive_row.dart` (`AegisDriveRow` — 76 px, radio, 10 px icon tile, chips, capacity bar amber > 95%, free text)
7. `place_tile.dart` (`AegisPlaceTile`)
8. `type_chip.dart` (`AegisTypeChip`)
9. `progress_header.dart` (`AegisProgressHeader`)
10. `filter_panel.dart` (`AegisFilterPanel`)
11. `file_card.dart` (`AegisFileCard` — 8 px thumbnail, status chip, checkbox, "Opens correctly" line)
12. `preview_drawer.dart` (`AegisPreviewDrawer`)
13. `action_bar.dart` (`AegisActionBar` — 72 px, selection summary, Save-to + validation, primary CTA)
14. `result_summary.dart` (`AegisResultSummary` — 3 stat boxes)
15. `info_row.dart` (`AegisInfoRow` — compact SSD/TRIM notice)
16. `toast_dialog.dart` (`AegisToast`, `AegisDialog`)

---

## 3. Execution Sequence

- **Step 0:** Write this plan (`docs/plans/visual-overhaul.md`) — DONE.
- **Step 1:** Icons (`lucide_icons`, ISC), Fonts (`IBMPlexSans` in `pubspec.yaml`), Logo (`AegisBrandLockup` 22-24 px + 15/600), `docs/DEPENDENCIES.md`. Verify `dart analyze` + `flutter test`.
- **Step 2:** `packages/aegis_ui` v3 tokens, `SimpleTheme`, and all 16+ components with dartdoc, semantics, keyboard focus, all states, and golden/widget tests. Verify `dart analyze` + `flutter test`.
- **Step 3:** Custom title bar (`TitleBarStyle.hidden`), 56 px top bar shell, splash screen updates. Verify `dart analyze` + `flutter test`.
- **Step 4:** Simple Mode 3 screens (`Choose`, `Scan & review`, `Recover`) + l10n keys + all states (loading, empty, error, disconnected, large data).
- **Step 5:** Backend changes (`simple_recovery_api.py`, `server.py`, `pytest` unit + e2e).
- **Step 6:** Professional Mode dark tokens + shared `aegis_ui` controls.
- **Step 7:** Quality gates (lint test for hard-coded hex/sizes, contrast test, goldens at 1280x800, keyboard flow, fidelity table, e2e, docs update, final report).

---

## 4. Risks & Mitigations

1. **Windows Custom Title Bar & DPI Scaling (100%-250%):** `TitleBarStyle.hidden` with `window_manager` can misalign maximize/restore or drag regions across DPI scales if `DragToMoveArea` and caption button hitboxes aren't tested on Windows. *Mitigation:* Use `window_manager`'s `DragToMoveArea`, explicit 46x56 caption buttons with hover/pressed states, and verify at 1280x800 and 960x600.
2. **Contrast Ratio Failures on v3 Token Adjustments:** Changing primary (`#1F5FD0`), muted (`#566175`), or warning (`#8A5300` on `#FFF1D6`) could subtly alter WCAG AA ratios. *Mitigation:* Run `contrast_checker_test.dart` immediately after updating `tokens.dart` and adjust only failing pairs.
3. **Breaking Existing Desktop Tests During 4-Step -> 3-Step Enum Migration:** Renaming `SimpleStep.scan`/`results`/`done` to `scanAndReview`/`recover` will require updating existing provider/navigation tests. *Mitigation:* Update all test references in the same commit as the enum change and run `flutter test` immediately.
4. **Thumbnail & Decoder Overhead in Backend:** Running independent decoders (`Pillow`, `zipfile`, `pypdf`) on large scans could slow down listing or exceed memory limits. *Mitigation:* Compute `opens_correctly` lazily or cache per artifact ID in the sandbox worker, bounding memory per item.

---

## 5. Deviation Log (Accessibility / Honesty vs Mockups)

*(To be populated during implementation if any mockup element conflicts with WCAG AA contrast, colour-blindness non-reliance, or honesty rules.)*
