# Architecture & Execution Plan: Professional Mode (Forensic Workspace)

> **Status:** Active  
> **Owner:** Principal Engineering  
> **Created:** 2026-11-25  
> **Visual Spec:** 4 attached mockups — (1) Evidence workspace, (2) Live scan console, (3) Audit and verification, (4) Report builder  
> **Standing Rules:** `AGENTS.md` + Evidence Rule (exact commands & raw output; statuses `PASS | FAIL | DOWNGRADED | PENDING-needs-<what>`)

---

## 1. Guiding Principles & Mockup Deviations

1. **One Engine, Two Audiences, One Design System:** Both Simple Mode and Professional Mode consume `packages/aegis_ui` and the same underlying `ReadOnlyMedia` / FastAPI recovery engine. Switching `Simple | Professional` preserves the active session and case.
2. **Source Media Is Sacred:** All hex reads, tree walks, previews, and sector maps route through `ReadOnlyMedia`. No write handle is ever opened on source media.
3. **Honesty & No Simulated Data:** No fixture filenames, static hashes, or simulated progress in production code. Demo mode is strictly gated behind `!kReleaseMode && AEGIS_DEMO` and displays a visible `"Demo data"` badge.
4. **Classifier Honesty Rule:** Classifier output appears **only** as `"Possible type (hint)"` inside the Inspector and **only** when `is_reliable == true`. Fragmented recovery items display `"Experimental"`.
5. **Documented Mockup Deviations:**
   - **Primary button foreground (`#4C8DF0`):** `#FFFFFF` on `#4C8DF0` measures `3.29:1` (< WCAG AA `4.5:1`). Filled primary controls use `#12161C` foreground on `#4C8DF0` (`5.51:1`) or `#2B6DE0` background with `#FFFFFF` (`4.82:1`).
   - **Illustrative mockup values:** Case `MW-2026-014`, `IMG_20240314_1142.jpg`, `WDC WD10EZEX`, and static hashes in the mockups are visual placeholders only and are forbidden in production code.
   - **Role-based restrictions:** Auditor role is read-only; mutating actions (Start/Pause/Stop scan, Restore, Generate report to disk, Settings) are disabled/hidden with a plain-language reason.
   - **Tamper & Error States:** Beyond the "Verified" happy path in Mockup 3, all screens implement loading, empty, error, disconnected, and tamper-alert states.

---

## 2. Step 0 — Foundation First (Blocker)

Execute `docs/plans/aegis-ui-extraction.md` before building any Professional Mode screen:

1. **`packages/aegis_ui` extraction:**
   - `lib/theme/tokens.dart`: Light, Dark, High-Contrast tokens for Simple Mode + Professional Mode (`#12161C` bg, `#171C24` panel, `#2A313C` border, `#E6EAF0` text, `#9AA6B5` muted, `#4C8DF0` primary, `#3FBF7F` success, `#E0A240` warning, `#F0746B` danger, `#223049` selected row, compact density `13 px` UI / bundled monospace for hashes, offsets, paths, hex).
   - `lib/theme/simple_theme.dart` & `lib/theme/forensic_theme.dart`: Light, Dark, and High-Contrast theme builders.
   - `lib/components/`: `AegisBrandMark`, `AegisBrandLockup`, `StatusBadge`, `ActionBar`, `ProgressRing`, `StepIndicator`, `PreviewPanel`, `EmptyState`.
   - `lib/utils/`: `contrast_checker.dart` (WCAG AA `>=4.5:1`, AAA `>=7.0:1`), `formatters.dart`.
   - Tests in `packages/aegis_ui/test/contrast_test.dart` and `component_test.dart`.
   - `aegis_forensic_desktop` consumes `aegis_ui` via path dependency; duplicated local theme/widget definitions removed; Simple Mode golden diff verified clean.
2. **Typed API Client & Contract Test:**
   - Generate/update typed Dart client from `api/openapi.json` (`lib/services/api_client.dart` / `api_models.dart`) with contract test verifying endpoint paths, methods, and schemas against `api/openapi.json`.
   - Riverpod providers, sealed plain-language failure mapping (`AegisFailure`).
3. **Localization & Copy Lint:**
   - Add `expert.*` keys to `lib/l10n/intl_en.arb` (and `intl_ny.arb`).
   - Run `copy_lint_test.dart` covering all `expert.*` keys (no marketing overclaims, no compliance claims).
4. **Gate:** `dart analyze` = 0 issues across `packages/aegis_ui` and `aegis_forensic_desktop`, full Flutter suite green, full Python suite green before starting Step 1/2.

---

## 3. Step 1 — Backend Facade for Professional Mode

All endpoints authenticated, role-checked (`examiner` | `auditor` | `admin`), strict Pydantic models, OpenAPI (`api/openapi.json`) regenerated, and tested (auth/role, validation, happy path, error path):

1. **Cases (`/api/cases`):** Create, open, list, archive cases (`case_id`, `title`, `examiner`, `organisation`, `notes`), attach evidence sources with identity (`serial`, `size`, `geometry`, `acquisition_hash`, `verification_hash`).
2. **Evidence Tree (`/api/cases/{id}/tree`):** Wraps/extends FS endpoints (`volumes`, `children`, `node`, `timeline`) with paging, state filter, search, per-node counts, and `"unallocated/carved"` + `"unpartitioned gap"` pseudo-branches.
3. **Artifact Query (`/api/cases/{id}/artifacts`):** Filters (`state`, `recoverability`, `type`, `size_min/max`, `date_from/to`, `source: filesystem|carved`, `repaired`, `experimental`), sort, facet counts, cursor paging, saved filters, and bulk actions (`restore`, `export-hashes`, `tag`, `bookmark`).
4. **Inspector (`/api/cases/{id}/artifacts/{aid}/...` & `/media/{mid}/hex`):**
   - Bounded, aligned hex range reads through `ReadOnlyMedia`.
   - Bounded byte/ASCII/UTF-16 search & bounded strings extraction.
   - Metadata (`$SI` vs `$FN` MACB + USN events), provenance (data runs, LCNs, source offsets, overwritten percent).
   - Sandbox-decoded preview + header structure annotations (JPEG markers, PNG chunks, ZIP headers) via validators.
5. **Sector Map (`/api/cases/{id}/media/{mid}/sectormap`):** Tiled LOD aggregation (`zoom`, `x_start`, `x_end`) returning per-tile counts (`unscanned`, `scanned`, `artifact_density`, `read_errors`, `partition_boundaries`) fast enough for millions of blocks.
6. **Live Metrics WebSocket (`/api/cases/{id}/ws`):** Throughput, stage states/percentages from real pipeline events, checkpoint timestamps, read-error counts, latest finds (IDs only), rate-limited to $\le 4$ messages/sec.
7. **Audit & Verification (`/api/cases/{id}/audit`):** Paged audit entries, action/operator filter, `POST /verify` running real hash-chain, checkpoint signature, manifest signature, and artifact hash checks (`per-check` results), `POST /verifier-bundle` exporting case folder + public key + `tools/aegis_verify.py`, and JSONL export. Auditor is read-only.
8. **Reports (`/api/cases/{id}/reports`):** Templates, section list, examiner/case fields, live HTML preview (`autoescape=True`), sandboxed PDF/HTML/CSV generation into case folder embedding signed manifest & verification steps.
9. **Ground-Truth E2E Test:** Synthetic image -> open case -> walk -> query -> hex range equals source bytes -> restore -> verify -> report -> `tools/aegis_verify.py` passes on case folder, and fails after a 1-byte tamper.

---

## 4. Step 2 — Professional Mode Screens

1. **Shell & Case Home:**
   - Top bar (`AegisBrandLockup`, case name, `Ctrl+K` command palette, audit-chain status badge, `Simple | Professional` toggle).
   - Tab strip (`Evidence`, `Live scan`, `Timeline`, `Audit`, `Reports`) + Status bar (`selection / scan / audit summary`, `"Source read-only"`, `"Working offline - nothing leaves this computer"`).
   - Case Home (create/open/switch/archive case, attach source).
2. **Evidence Workspace:**
   - `LazyTree` (async children, keyboard nav, counts).
   - Virtualised `DataTable` (sticky header, column resize/reorder/sort, facet chips, Shift/Ctrl multi-select, context menu, bulk actions) + `Table | Gallery | Timeline` switch.
   - Inspector (`Preview | Hex | Metadata | Strings | Provenance`) with virtualised multi-GB hex viewer, selectable ranges, Go to offset, search, header annotations, entropy minimap, copy as hex/ASCII.
3. **Live Scan Console:**
   - `SectorMapCanvas` (tiled LOD, zoom/pan, hover tooltip), throughput chart, pipeline stages, progress, Pause/Resume/Stop, checkpoint indicator, latest finds with real thumbnails, read-error strip.
4. **Timeline Tab:**
   - MACB (`$SI` / `$FN`) and USN events, zoom, filters, click-through to artifacts.
5. **Audit & Verification:**
   - Virtual-scrolled chain table with highlighted checkpoint rows, verification panel with per-check results, red tamper-alert banner, `Verify again`, `Export verifier bundle`, `Export JSONL`.
6. **Report Builder:**
   - Template, fields, section toggles, live preview, format/destination, `Generate report` with progress, open-folder action, plain-language validation errors.

---

## 5. Step 3 — Quality Bars & Verification

- Wiring audit (`no_fixture_in_production_test.dart`) extended to Professional Mode.
- Keyboard-only operation, `Ctrl+K` command palette, shortcut help overlay (`?` / `F1`).
- Widget tests (loading, empty, error, disconnected, large-data), goldens (dark, light, high-contrast, 150% text scale), overflow matrix (`1280x720` to `2560x1440`, `1.0/1.5/2.0`), accessibility checks, performance tests (1M tree/table rows, multi-GB hex, multi-million block sector map), role behaviour (`examiner` vs `auditor` vs `admin`), and live integration test against the real backend on a synthetic image.
- Documentation updates: `FRONTEND.md`, `FRONTEND_STATUS.md`, `WIRING_AUDIT.md`, `FLOW.md`, `TRUTH_MATRIX.md`, `SRS`, `CHANGELOG.md`.
