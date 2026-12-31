# AegisRecover Simple Mode Wiring Audit

**Date:** 2026-11-23  
**Auditor:** Aegis Principal Engineer  
**Compliance Target:** AGENTS.md Forensic Non-Negotiables & Honest UI State  

---

## 1. Executive Summary

A comprehensive forensic audit of `aegis_forensic_desktop/lib/` was conducted to identify:
1. Hardcoded mockup sample data, canned filenames, and mock fallback values.
2. Simulated progress loops and artificial timers in production code paths.
3. Unwired API endpoints where the UI previously simulated progression or jumped optimistically to success states.
4. The exact root cause for Defect 1: reaching the Scanning screen without a selected location.

---

## 2. Inventory of Providers and Screens

| Component | Source File | Current Data Source | Audit Finding | Remediation Required |
|---|---|---|---|---|
| `locationsProvider` | `lib/providers/simple_recovery_providers.dart` | Live `GET /api/locations` with hardcoded catch fallback | Contains hardcoded drive list (`drive_c`, `drive_d`, `drive_e`, `recycle_bin`, etc.) in catch block | Remove hardcoded fallback list in production. Surface honest connectivity error if backend is unavailable. Move mock fixtures strictly under `test/` or demo mode. |
| `selectedLocationProvider` | `lib/providers/simple_recovery_providers.dart` | User interaction | Clean StateProvider | Retain. Guard transitions using the new session state machine. |
| `selectedCategoriesProvider` | `lib/providers/simple_recovery_providers.dart` | User interaction | Clean StateProvider (default: photos, videos, documents) | Retain. |
| `activeRecoveryIdProvider` | `lib/providers/simple_recovery_providers.dart` | Set on `POST /api/recoveries` | Clean StateProvider | Ensure nullability is strictly enforced by session state machine. |
| `recoveryStatusProvider` | `lib/providers/simple_recovery_providers.dart` | Live polling / mock fallback | Canned status injected when backend fails | Remove mock injection. Live status only. |
| `recoveryItemsProvider` | `lib/providers/simple_recovery_providers.dart` | Live `GET /items` / mock fallback | Injected with 6 hardcoded mockup files in `_stepMockProgress` | Purge canned items. Discoveries must come exclusively from backend API. |
| `restoreResultsProvider` | `lib/providers/simple_recovery_providers.dart` | Unpopulated | StateProvider was never updated by `ResultsView` before navigation | Wire to `POST /api/recoveries/{id}/restore`. Require non-null response before navigation to Done. |
| `ChooseLocationView` | `lib/views/simple/choose_location_view.dart` | Live API + catch fallback | Sets `activeRecoveryIdProvider = 'rec_local_mock'` on failure | Remove fake recovery ID generation. Display banner with error and retry action. |
| `ScanningView` | `lib/views/simple/scanning_view.dart` | Live polling + `_stepMockProgress` simulation | Hardcoded file list (`IMG_4821.JPG`, `VID_0093.MP4`, `Receipt_Oct.PDF`), canned fallbacks (`SanDisk USB (E:)`, `38%`, `2847 files`, `11.3 GB`) | Completely eliminate `_stepMockProgress()`. Remove all canned fallbacks; display actual live telemetry or honest empty/loading state. |
| `ResultsView` | `lib/views/simple/results_view.dart` | Reads `recoveryItemsProvider` | Thumbnails are static file icons (`Icon(Icons.insert_drive_file_outlined)`). "Recover selected" navigated to `SimpleStep.done` without calling backend | Implement real thumbnail loader (`GET /api/recoveries/{id}/items/{id}/thumbnail`) with memory cache. Call `POST /api/recoveries/{id}/restore` and await real result. |
| `DoneView` | `lib/views/simple/done_view.dart` | Reads `restoreResultsProvider` | Rendered green check mark and "0 of 0 files recovered" when results was null; report link threw toast | Render based strictly on verified backend `RestoreResponse`. Forbid "0 of 0" success state. |

---

## 3. Analysis of Defect 1: Scanning Screen Reached Without Location

### How Was it Possible?
1. **Unconstrained State Transition:**  
   Navigation in Simple Mode was governed by an unguarded `StateProvider<SimpleStep>` (`simpleStepProvider`). Any widget or callback could mutate this state to `SimpleStep.scan` without verifying prerequisites.
2. **Missing Session State Machine:**  
   There was no centralized state machine enforcing prerequisite state invariants (e.g., `LocationChosen` -> `Scanning` requires a verified non-null `LocationItem` AND a confirmed `recovery_id` from `POST /api/recoveries`).
3. **Pervasive Canned Fallbacks in `ScanningView`:**  
   When `ScanningView` was mounted with `loc == null` and `status == null`:
   - `locationTitle` evaluated to `'SanDisk USB (E:)'`
   - `stageText` evaluated to `'Deep scan · 38%'`
   - `percent` evaluated to `0.38`
   - `filesFound` evaluated to `2847`
   - `scannedGB` evaluated to `11.3`
   - `totalGB` evaluated to `29.8`
   - `etaText` evaluated to `'About 6 minutes left'`
   - Category counts evaluated to `photos: 1284, videos: 96, docs: 412, other: 1055`
   
   Because every variable had an attractive mockup fallback, an uninitialized view masqueraded as a live scan in progress.

### Remediation
1. Introduce `AppSessionState` as a formal Riverpod StateNotifier enforcing strict enum states: `idle`, `locationChosen`, `scanning`, `scanComplete`, `selecting`, `recovering`, `done`, `error`.
2. Reject any attempt to transition to `scanning` without a valid location and active backend recovery ID.
3. Remove all canned fallbacks in `ScanningView`. Null telemetry must display indeterminate indicators or real zeros ("0 files found", "0 B of X checked", "Calculating...").

---

## 4. Audit of Simulated Timers and Delays

1. `ScanningView._startPolling()`: Uses `Timer.periodic(500ms)`. This is a legitimate HTTP polling loop for real backend telemetry, NOT a simulation. It is retained.
2. `ScanningView._stepMockProgress()`: Artificially simulated scan progress (incrementing by 2% on timer ticks). **REMOVED**.
3. `StartupNotifier`: Uses small bounded delays (150ms) for splash step pacing and ensuring minimum splash visibility (600ms) to avoid window flashing. Retained with test mode bypass (`FLUTTER_TEST`).

---

## 5. Next Steps

- **Step 1b:** Implement `--dart-define=AEGIS_DEMO=true` isolation. Remove production fixtures. Add AST/source-scanning regression tests in `test/no_fixture_in_production_test.dart`.
- **Step 1c:** Implement debug diagnostics overlay (`Ctrl+Shift+D`).
- **Step 2:** Implement `session_state.dart` and `docs/FLOW.md`.

---

## 6. Professional Mode Wiring Audit (2026-11-26)

Professional Mode (`ProShell`, `ProWorkspaceNotifier`, and `lib/views/pro/*.dart`) was audited against the same zero-fixture, zero-simulation standard:

| Component | Source File | Live Data Source | Audit Status |
|---|---|---|---|
| `ProWorkspaceNotifier` | `lib/providers/pro_workspace_provider.dart` | `AegisOpenApiClient` (`/api/pro/cases`, `/tree`, `/artifacts`, `/hex`, `/sector-map`, `/timeline`, `/audit`, `/reports`) | **CLEAN** — No hardcoded cases, files, hex bytes, or simulated scan timers. |
| `ProCasesView` | `lib/views/pro/pro_cases_view.dart` | `GET /api/pro/cases`, `POST /api/pro/cases` | **CLEAN** — Displays empty state when no cases exist and `AegisFailure` banner when disconnected. |
| `ProEvidenceView` | `lib/views/pro/pro_evidence_view.dart` | `GET /api/pro/cases/{id}/tree`, `POST .../artifacts/query`, `GET .../artifacts/{id}/inspector`, `GET .../hex` | **CLEAN** — Bounded hex reads, honest recoverability badges, classifier hint gated on `is_reliable == true`. |
| `ProLiveScanView` | `lib/views/pro/pro_live_scan_view.dart` | `GET .../sector-map`, `WS /api/pro/cases/{id}/events`, `POST .../scan/{start,pause,resume,stop}` | **CLEAN** — No synthetic progress ticks; reflects live backend stage telemetry. |
| `ProTimelineView` | `lib/views/pro/pro_timeline_view.dart` | `GET /api/pro/cases/{id}/timeline` | **CLEAN** — Displays MACB (`$SI`/`$FN`) and USN events from backend. |
| `ProAuditView` | `lib/views/pro/pro_audit_view.dart` | `GET .../audit`, `POST .../audit/verify`, `POST .../audit/verifier-bundle` | **CLEAN** — Real Ed25519 + hash-chain verification and explicit `TAMPERED` alert state. |
| `ProReportsView` | `lib/views/pro/pro_reports_view.dart` | `GET .../reports/meta`, `POST .../reports/preview`, `POST .../reports/generate` | **CLEAN** — Server-rendered HTML preview & PDF/HTML/CSV export. |

- **Regression Guard:** `test/no_fixture_in_production_test.dart` was extended to forbid Professional Mode mockup strings (`MW-2026-014`, `WDC WD10EZEX`, `Mwafulirwa`, `Budget_2024`, `IMG_20240314`, `Photo 0412`) anywhere in `lib/` outside `lib/demo/`.
