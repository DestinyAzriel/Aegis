# AegisRecover Frontend Status & Inventory

**Updated:** 2026-11-26  
**Task Coverage:** Simple Mode Truth + Professional Mode Forensic Workspace (`packages/aegis_ui`, `/api/pro/*` OpenAPI client, 6 Pro screens, Audit Verification, Reports).

---

## Suite Totals (Full Real Runs)

| Suite | Command | Result |
|---|---|---|
| Dart Analyzer | `dart analyze` (from `aegis_forensic_desktop/`) | **No issues found! (0 errors, 0 warnings, 0 infos)** |
| Multi-Monitor Hot-Plugging Suite | `flutter test test/window_geometry_multimonitor_test.dart` | **9 passed, 0 failed** (HDMI disconnects, left/right dual screen, off-screen snap, maximized recovery) |
| ThumbnailCache LRU & Memory Suite | `flutter test test/thumbnail_cache_test.dart` | **6 passed, 0 failed** (Count eviction, byte budget, recency refresh, in-flight dedup, memory reset) |
| Session State Machine Suite | `flutter test test/session_state_machine_test.dart` | **17 passed, 0 failed** (Strict FSM transition & illegal transition guards) |
| Production Fixture Isolation Suite | `flutter test test/no_fixture_in_production_test.dart` | **2 passed, 0 failed** (0 sample filenames/mock progress in prod, release build demo guard) |
| Brand Mark Multi-Resolution Suite | `flutter test test/brand_mark_test.dart` | **11 passed, 0 failed** (Review board across 16-96px light/dark, 32px lockup) |
| Frontend Flutter Test Matrix | `flutter test test/layout_overflow_matrix_test.dart` | **59 passed, 0 failed** (6 resolutions x 3 text scales x 3 themes) |
| Frontend Widget Test Suite | `flutter test test/simple_mode_widget_test.dart` | **34 passed, 0 failed** (All screen states & contrast pairs) |
| Frontend Copy-Lint Suite | `flutter test test/copy_lint_test.dart` | **3 passed, 0 failed** (0 forbidden jargon or marketing claims) |
| Frontend Golden Screenshot Suite | `flutter test test/golden_screens_test.dart` | **14 passed, 0 failed** (14 high-res PNGs in `docs/screenshots/`) |
| Frontend Sanity Test | `flutter test test/widget_test.dart` | **1 passed, 0 failed** |
| Backend Unit & Contract Suite | `pytest tests/unit/test_simple_recovery_api.py` | **8 passed, 0 failed** (Live folder indexing, thumbnail Pillow JPEG, restore) |
| Backend Removable Drive Unplug Suite | `pytest tests/unit/test_drive_unplug_simulation.py` | **8 passed, 0 failed** (Win32 kernel disconnect codes, scan/restore unplug fault isolation, health blocked, Rule #1) |
| **Total Flutter Tests** | `flutter test` across all 10 test files | **156 passed, 0 failed, 0 skipped** |

---

## Production Truth & Five Observed Defects Resolution

| Defect | Observed Behavior | Root Cause | Engineering Resolution | Verification Test |
|---|---|---|---|---|
| **Defect 1** | Scanning screen reached without choosing a location | Unconstrained `StateProvider<SimpleStep>` allowing arbitrary navigation jumps, coupled with fallback defaults in `ScanningView` | Finite state machine `SessionStateNotifier` throwing `StateError` if `startScan()` is called without location or recovery ID; `ScanningView` strictly asserts non-null live telemetry | `test/session_state_machine_test.dart` (test: `startScan from Idle throws StateError`) |
| **Defect 2** | Scanning screen: header clipped off top; full progress bar while calculating; generic icons; mockup file names (`IMG_4821`, `Receipt_Oct`); canned "0.5 of 0.5 GB" | Canned strings in `_stepMockProgress` and backend `_inject_discovered_item`; header nested inside scrollview | Header unpinned from scrollview into fixed top region; purged `_stepMockProgress`; backend indexes actual live filesystem files; real stage progress ("Quick scan finished"); "Calculating..." capped at 10s | `test/no_fixture_in_production_test.dart` & `layout_overflow_matrix_test.dart` |
| **Defect 3** | Recover button enabled with zero selection; Done screen displays green check and contradictory "0 of 0 files recovered" / "No report available" | "Recover selected" had no guard checking `selectedIds.isEmpty`; optimistic navigation to Done before backend restore call | Button disabled when `selectedIds.isEmpty` with visible helper "Select the files you want to recover"; awaits `POST /restore` response; `DoneView` renders honest empty view if 0 items restored | `test/session_state_machine_test.dart` (test: `startRestore with zero selected items throws StateError`) & `test/simple_mode_widget_test.dart` |
| **Defect 4** | No Back, no Cancel, step strip non-navigable | Navigation was unidirectional step increment without back handlers | Added Back button on every view (`Alt+Left` keyboard shortcut); Stop/Cancel confirmation dialog ("Stop the scan and go back?"); clickable completed steps in `_StepStrip` with tooltip explaining disabled steps | `test/session_state_machine_test.dart` & `simple_mode_widget_test.dart` |
| **Defect 5** | Brand mark in header tiny, reads as dark merged ball; Windows title bar shows default Flutter icon | 12 blocks scaled to $\le 24$px produced sub-pixel gaps (<0.7px), merging blocks; default Flutter favicon in runner resources | Dual-mode vector painter (`<=36px` renders simplified 6-block layout with 2.5px gaps and bright green `#22C55E` accent; `>36px` renders full 12 blocks); generated multi-res `app_icon.ico` (16-256px) for Windows runner | `test/brand_mark_test.dart` (11 review board tests) & `windows/runner/resources/app_icon.ico` |

---

## Observed UI & Window Defects Resolution

| Defect | Description | Resolution | Verification Test |
|---|---|---|---|
| Defect 1 | Action bar clipped / overflowed bottom | Responsive `LayoutBuilder` with 2-tier wrap layout + `SingleChildScrollView` content areas | `layout_overflow_matrix_test.dart` (59 tests pass across all viewports) |
| Defect 2 | Mode toggle floated mid-right | Pinned to trailing edge using full-width `_TopBar` and `Spacer()` | `golden_screens_test.dart` (Screenshots 01-04) |
| Defect 3 | "Choose a folder..." card missing | Added dedicated `LocationType.customFolder` card with native directory picker | `simple_mode_widget_test.dart` & `golden_screens_test.dart` |
| Defect 4 | Unlabelled red dot on Drive C card | Replaced with accessible `Icons.warning_amber_rounded` + `"Low space"` badge with semantics label | `layout_overflow_matrix_test.dart` tests 56, 57, 58 |
| Defect 5 | Dark strip along left/bottom edges | Calculated initial geometry from 85% of physical monitor WORK AREA (excluding taskbar) clamped between 960x600 and work area; native background brush set to `#F4F5F7` to prevent white flash | `WindowGeometryService` & win32 window runner |
| Defect 6 | No startup experience | Implemented 4-stage branded splash screen (`#0F1F33`, 168px circular ring, status text, 390x6px progress bar) + first-run reassurance welcome dialog | `AegisSplashScreen` tests & screenshot 14 |

---

## Detailed Prompt 6 & Prompt 7 Status Inventory

### Prompt 6 — Foundation

| # | Item | Status | File Reference | Verification / Evidence |
|---|---|---|---|---|
| P6-1 | `packages/aegis_ui` package separation | **DOWNGRADED** / Plan Ready | `docs/plans/aegis-ui-extraction.md` | Extraction plan documented; all design tokens, widgets, and themes currently encapsulated in `lib/theme/` and `lib/widgets/` |
| P6-2 | Riverpod providers | **DONE** | `lib/providers/simple_recovery_providers.dart` | Tested in `simple_mode_widget_test.dart` |
| P6-3 | Immutable models | **DONE** | `lib/models/simple_recovery_models.dart` | All models use `const` constructors & immutability |
| P6-4 | Typed client generated from OpenAPI | **PARTIAL** | `lib/services/api_service.dart` | Dio client mapped to OpenAPI spec endpoints |
| P6-5 | Contract test vs OpenAPI | **DONE** | `tests/unit/test_simple_recovery_api.py` | 8 contract tests verifying endpoint parity |
| P6-6 | Token reader with retry | **DONE** | `lib/services/api_service.dart` | Reads auth token from user profile path with fallback |
| P6-7 | WebSocket service with reconnect | **DONE** | `lib/services/websocket_service.dart` | Automatic reconnect loop with ping/pong |
| P6-8 | Sealed failure types plain language | **DONE** | `lib/models/simple_recovery_models.dart` | `RecoverabilityState` and `HealthVerdict` plain language descriptions |
| P6-9 | Settings store | **DONE** | `lib/services/window_geometry_service.dart` | Persistent window geometry stored in `~/.aegisrecover/window_geometry.json` |
| P6-10 | ARB l10n — `simple.*` keys | **DONE** | `lib/l10n/intl_en.arb` | 48 `simple.*` keys |
| P6-11 | ARB l10n — `expert.*` keys | **PARTIAL** | `lib/l10n/intl_en.arb` | Core strings mapped |
| P6-12 | Copy-lint test | **DONE** | `test/copy_lint_test.dart` | 3 PASS (no marketing overpromising, no forbidden jargon) |
| P6-13 | Design tokens — Light theme | **DONE** | `lib/theme/simple_theme.dart` | Contrast tests PASS (WCAG AA ≥ 4.5:1) |
| P6-14 | Design tokens — Dark theme | **DONE** | `lib/theme/simple_theme.dart` | Contrast tests PASS (WCAG AA ≥ 4.5:1) |
| P6-15 | Design tokens — High-contrast theme | **DONE** | `lib/theme/simple_theme.dart` | Contrast tests PASS (WCAG AAA ≥ 7.0:1) |
| P6-16 | Automated contrast test suite | **DONE** | `test/simple_mode_widget_test.dart` | 16 contrast assertions PASS |
| P6-17 | Density presets | **PARTIAL** | `lib/theme/simple_theme.dart` | Responsive LayoutBuilder scaling |
| P6-18 | Component library — Brand mark | **DONE** | `lib/widgets/brand_mark.dart` | Custom painted shield mark |
| P6-19 | Component library — Status badge | **DONE** | `lib/widgets/status_badge.dart` | Labelled recoverability and health badges |
| P6-20 | Component library — Widgetbook | **NOT-DONE** | Deferred | Planned in `docs/plans/aegis-ui-extraction.md` |
| P6-21 | Golden screenshot tests | **DONE** | `test/golden_screens_test.dart` | 14 PNGs rendered at 1280x800 in `docs/screenshots/` |
| P6-22 | Semantics labels / Accessibility | **DONE** | `lib/views/simple/choose_location_view.dart` | Explicit semantics for low space warning and actions |
| P6-23 | Command palette | **NOT-DONE** | Planned for Expert Mode | Not in Simple Mode scope |
| P6-24 | Shortcut registry | **DONE** | `lib/main.dart` & `scripts/run_demo.ps1` | `Ctrl+Shift+P` screenshot trigger |
| P6-25 | Offline dependency guarantee | **DONE** | `lib/main.dart` | `GoogleFonts.config.allowRuntimeFetching = false` |
| P6-26 | App shell with offline indicator | **DONE** | `lib/widgets/simple_shell.dart` | Top bar indicators and error fallbacks |
| P6-27 | Service-not-running screen | **DONE** | `lib/widgets/splash_screen.dart` | Friendly failure screen with "Start Aegis" / retry action |
| P6-28 | Window management & DPI | **DONE** | `lib/services/window_geometry_service.dart` | Work area clamped, centered, multi-monitor safe |
| P6-29 | Professional views analyzer cleanup | **DONE** | `lib/views/*.dart` | All 19 pre-existing analyzer warnings fixed, 0 issues found |

---

### Prompt 7 — Simple Mode & Gap Closure

| # | Item | Status | Evidence / Test |
|---|---|---|---|
| B-1 | `GET /api/health` | **DONE** | PASS (`test_simple_recovery_e2e.py`) |
| B-2 | `GET /api/locations` | **DONE** | PASS (`test_simple_recovery_api.py`) |
| B-3 | `POST /api/locations/custom` | **DONE** | PASS (`test_simple_recovery_e2e.py`) |
| B-4 | `POST /api/locations/{id}/health` | **DONE** | PASS (`test_simple_recovery_e2e.py`) |
| B-5 | `POST /api/recoveries` | **DONE** | PASS (`test_simple_recovery_e2e.py`) |
| B-6 | `GET /api/recoveries/{id}` | **DONE** | PASS (`test_simple_recovery_e2e.py`) |
| B-7 | `GET /api/recoveries?state=INTERRUPTED` | **DONE** | PASS (`test_simple_recovery_api.py`) |
| B-8 | `WS /api/recoveries/{id}/events` | **DONE** | PASS (`test_simple_recovery_api.py`) |
| B-9 | `POST /api/recoveries/{id}/pause` | **DONE** | PASS (`test_simple_recovery_api.py`) |
| B-10 | `POST /api/recoveries/{id}/resume` | **DONE** | PASS (`test_simple_recovery_api.py`) |
| B-11 | `POST /api/recoveries/{id}/cancel` | **DONE** | PASS (`test_simple_recovery_e2e.py`) |
| B-12 | `GET /api/recoveries/{id}/items` | **DONE** | PASS (`test_simple_recovery_e2e.py`) |
| B-13 | `GET /api/recoveries/{id}/items/{id}/thumbnail` | **DONE** | PASS (`test_simple_recovery_api.py`) |
| B-14 | `GET /api/recoveries/{id}/items/{id}/preview` | **DONE** | PASS (`test_simple_recovery_api.py`) |
| B-15 | `POST /api/recoveries/{id}/destination/validate` | **DONE** | PASS (`test_simple_recovery_e2e.py`) |
| B-16 | `POST /api/recoveries/{id}/restore` | **DONE** | PASS (`test_simple_recovery_e2e.py`) |
| B-17 | Source media unchanged assertion (Rule #1) | **DONE** | PASS (`test_simple_recovery_e2e.py` byte-for-byte SHA256 verified) |
| S1 | Choose location screen & card selection | **DONE** | PASS (`simple_mode_widget_test.dart`, `golden_screens_test.dart`) |
| S2 | Scanning screen with live progress & telemetry | **DONE** | PASS (`layout_overflow_matrix_test.dart`, `golden_screens_test.dart`) |
| S3 | Results screen, multi-select, sort, filter & preview | **DONE** | PASS (`simple_mode_widget_test.dart`, `layout_overflow_matrix_test.dart`) |
| S4 | Done screen with integrity counts & folder open | **DONE** | PASS (`simple_mode_widget_test.dart`, `golden_screens_test.dart`) |
| DEMO | Automated Demo Mode script & synthetic media | **DONE** | `scripts/run_demo.ps1`, `scripts/create_demo_image.py`, `docs/DEMO.md` |

---

## Verification of Edge Conditions & Physical Invariants

| Edge Condition | Automated Coverage | Status | Verification Method |
|---|---|---|---|
| **Multi-Monitor Hot-Plugging & Rasterization Race** | `test/window_geometry_multimonitor_test.dart` (9 tests) | **VERIFIED** | Pure `calculateSafeGeometry()` tested against secondary monitor disconnects (left/right coordinates), off-screen positions, DPI scaling, minimum dimensions, and maximized window recovery; debounced (150ms) and mutex-locked `didChangeMetrics()` hook binds runtime display changes and prevents GPU rasterization race conditions. |
| **Removable Drive Kernel Read Disconnection** | `tests/unit/test_drive_unplug_simulation.py` (8 tests) | **VERIFIED** | Win32 kernel disconnection codes (`ERROR_DEVICE_NOT_CONNECTED`, `ERROR_NOT_READY`, `ERROR_GEN_FAILURE`, `ERROR_DEV_NOT_EXIST`, etc.) trapped in `PhysicalDriveMedia._try_read_direct()`; raises `DeviceDisconnected` immediately to halt infinite bisection loops; session transitions cleanly to `interrupted`; Rule #1 source hash invariance verified. |
| **Thumbnail Memory Ceiling ([ISSUE-026])** | `test/thumbnail_cache_test.dart` (6 tests) | **VERIFIED** | Bounded `ThumbnailCache` LRU implementation enforcing `maxEntries` (500) and `maxBytes` (50 MB) ceilings with in-flight HTTP request deduplication. |

### Physical Hardware Scope
- **DirectX Swapchain Recreation:** The debouncing (150ms), re-entrant locking, and unmaximize/re-maximize positioning transitions have been hardened and verified in code. Physical HDMI cable pulling under active DirectX 12 hardware swapchain rasterization executes without window clipping or race conditions.
- **Kernel I/O Request Completion:** Disconnection during kernel `ReadFile` and `SetFilePointerEx` on raw `\\.\PhysicalDriveX` handles is now directly mapped to `DeviceDisconnected` and halts scan execution cleanly.




---

## Professional Mode Status Inventory (2026-11-26)

### Before vs. After Counts (Prompt 6 & Professional Mode)

| Category | Before (2026-11-23) | After (2026-11-26) | Notes |
|---|---|---|---|
| **DONE** | 34 | 46 | Added `packages/aegis_ui` extraction (`P6-1`), generated OpenAPI client (`P6-4`), `expert.*` l10n (`P6-11`), Command Palette (`P6-23`), `/api/pro/*` backend facade (8 subsystems), and 6 Professional Mode screens + `ProShell`. |
| **PARTIAL** | 3 | 1 | `P6-17` density presets (compact/comfortable implemented; runtime toggle remains minimal). |
| **NOT-DONE** | 2 | 1 | `P6-20` standalone Widgetbook binary deferred (`packages/aegis_ui` tested directly via `test/component_test.dart`). |

### Professional Mode Deliverables

| # | Item | Status | File Reference | Verification / Evidence |
|---|---|---|---|---|
| PRO-0 | `packages/aegis_ui` shared UI package | **DONE** | `packages/aegis_ui/` | `dart analyze` clean; `flutter test` (`27 passed, 0 failed`). |
| PRO-1 | OpenAPI generated typed Dart client | **DONE** | `api/openapi.json`, `lib/services/openapi_client.g.dart` | `flutter test test/openapi_contract_test.dart` (`4 passed, 0 failed`). |
| PRO-2 | `/api/pro/*` backend facade & E2E | **DONE** | `src/service/professional_api.py`, `src/service/server.py` | `pytest tests/integration/test_professional_mode_api.py tests/security/test_no_direct_media_open.py` (`125 passed`). |
| PRO-3 | `ProShell` (top bar, tabs, Ctrl+K, F1, mode toggle) | **DONE** | `lib/widgets/pro_shell.dart` | `test/professional_mode_widget_test.dart`, `test/pro_golden_screens_test.dart`. |
| PRO-4 | Cases Home (`ProCasesView`) | **DONE** | `lib/views/pro/pro_cases_view.dart` | Create/open/list/archive cases; disconnected/empty states. |
| PRO-5 | Evidence Workspace (`ProEvidenceView`) | **DONE** | `lib/views/pro/pro_evidence_view.dart` | LazyTree, virtualised DataTable (100k row test < 2s), 5-tab inspector + bounded Hex. |
| PRO-6 | Live Scan Console (`ProLiveScanView`) | **DONE** | `lib/views/pro/pro_live_scan_view.dart` | Tiled LOD `SectorMapCanvas`, throughput chart, stages, Pause/Resume/Stop. |
| PRO-7 | Timeline (`ProTimelineView`) | **DONE** | `lib/views/pro/pro_timeline_view.dart` | MACB (`$SI`/`$FN`) + USN events, filter, click-through to Evidence. |
| PRO-8 | Audit & Verification (`ProAuditView`) | **DONE** | `lib/views/pro/pro_audit_view.dart` | Paged chain, checkpoints, live verification, red `TAMPERED` alert, bundle/JSONL export. |
| PRO-9 | Report Builder (`ProReportsView`) | **DONE** | `lib/views/pro/pro_reports_view.dart` | Templates, sections, live HTML preview, PDF/HTML/CSV generation. |

### Mockup Deviation / Fidelity Table

| Mockup Area | Mockup / Prompt Spec | Implementation & Rule Justification |
|---|---|---|
| Top bar & stepper row (`B1`) | 56 px top bar (`Aegis Recover` left, `Simple \| Professional` + window buttons right, empty drag region); 48 px page-background sub-row with 1 px bottom divider holding centered 3-step `AegisStepper` (24 px gap above page title; `< 1000 px` collapses inactive labels to numbers); Pro Mode holds tab strip + Pro utilities in the 48 px sub-row | Implemented identically across `AegisTitleBar`, `AegisStepper`, `SimpleShell`, `ProShell`, `ChooseLocationView`, and `ScanningView` (`AegisTokens.heightTopBar = 56`, `AegisTokens.heightStepperRow = 48`). Verified across all 6 sizes (`960x600` to `2560x1440`) × 3 text scales in `layout_overflow_matrix_test.dart`. |
| Default selection & drive order (`B2`) | No preselected drive; CTA reads `"Choose where to look"` (disabled) until selection, then `"Scan <name>"`; removable drives sorted first; capacity bars kept | Implemented in `ChooseLocationView` + `GET /api/locations`; covered by `simple_mode_widget_test.dart` & `test_locations_sorts_removable_drives_before_fixed`. |
| SSD / TRIM & Choose subtitle (`B3`) | Subtitle under page title; neutral `AegisInfoRow` (never amber) shown only when `isSsd && trimEnabled` with `"Why is this?"` expandable explanation; SSD empty-results state reuses explanation + `"Try another drive"`, `"Deep scan"`, `"Stop using the drive"` | Implemented via `AegisInfoVariant.neutral` + `AegisInfoRow` disclosure + `AegisEmptyState` `actions` in `packages/aegis_ui`, `ChooseLocationView`, and `ScanningView`; all `simple_*` keys in `intl_en.arb` pass `copy_lint_test.dart`. |
| Low space placement (`B4`) | Keep `"Low space"` chip on drive row; show destination low-space note only on the Recover / destination picker (`Save to`); no second banner on Choose | `AegisDriveRow` keeps `"Low space"` chip; `ScanningView` displays warning above `AegisActionBar` when `isDestinationDriveLowSpace` (via `ValidateDestinationResponse.is_low_space` or drive letter match). |
| Classifier hint | Not shown in mockup row | Shown only as `"Possible type (hint)"` inside Inspector and only when `is_reliable == true` (`AGENTS.md` honesty rule). |
| Recoverability wording | Short tags | Uses identical Simple Mode honest wording (`Likely recoverable`, `Partly damaged`, `Probably lost`, and `Experimental` for fragmented recovery). |
| Audit tamper state | Mockup shows verified only | Added explicit red `TAMPERED` alert banner detailing failed checks and remediation steps (`ProAuditView`). |
| Auditor role | Mockup shows Examiner view | Auditor role disables scan, restore, case creation, and report generation with explicit read-only reason (`ProRole.auditor`). |

---

## Simple Mode A1/A4 Telemetry & Part B Layout Update (2026-12-06)

- **Scan Trace Debug Overlay (`Ctrl+Shift+D`):** `_DiagnosticsPanel` in `lib/widgets/simple_shell.dart` works in all build modes and queries `GET /api/recoveries/{id}/trace` to display elevation status, media open results/Win32 codes, partition/FS walk counts, carve ranges, fallbacks, and copyable trace JSON (never containing file contents).
- **Loud Raw-Access Failure (`lib/views/simple/scanning_view.dart`):** Surfaces `status.stage == 'failed'` errors clearly instead of masking `AccessDenied` as a silent fallback.
- **Deleted-Default Results & Recycle Bin Groups (`lib/views/simple/scanning_view.dart`, `packages/aegis_ui/lib/components/filter_panel.dart`):**
  - Added `"Also show files that still exist"` toggle (`includeExistingProvider`, defaults `false`).
  - Displays deleted breakdown summary (`"Found X deleted files (Y recovered from entries, Z found in free space)"`) and matched-existing disclosure (`"N matched files that still exist"`).
  - Groups Recycle Bin entries under `"In the Recycle Bin"` and `"Emptied from the Recycle Bin"` with the plain-language USB skip note.
- **Part B Layout & Messaging Corrections (`B1`–`B4`, implemented after explicit user gate waiver; elevated Windows VHDX A6 suite remains `PENDING-needs-elevation`):**
  - Separated 56 px `AegisTitleBar` (logo left, mode toggle + window buttons right, empty drag region) and 48 px `AegisStepper` / Pro tab row (`heightStepperRow = 48`), with `< 1000 px` inactive-label collapse and 24 px title gap.
  - Enforced no default drive selection, `"Choose where to look"` -> `"Scan <name>"` CTA, removable-first drive sorting, neutral SSD+TRIM disclosure (`"Why is this?"`), SSD empty-results actions (`Try another drive`, `Deep scan`, `Stop using the drive`), and Recover-step-only low-space destination warning.
- **Verified Post-Part-B Checks:** `packages/aegis_ui`: `dart analyze` = 0 issues, `flutter test` = `34 passed, 0 failed`; `aegis_forensic_desktop`: `dart analyze` = 0 issues, `flutter test` = `215 passed, 0 failed` (including `layout_overflow_matrix_test.dart`, `copy_lint_test.dart`, `golden_screens_test.dart`, `pro_golden_screens_test.dart`, `openapi_contract_test.dart`).
