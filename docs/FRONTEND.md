# AegisRecover Frontend Architecture & Design Specification

**Date:** 2026-11-20  
**Stack:** Flutter Desktop (Windows / macOS / Linux) + Riverpod 2.5 + Dio  
**Architecture:** Single engine, two modes (Simple Mode and Professional Mode), unified design tokens.

---

## 1. Product Vision & Dual-Audience Shell

AegisRecover implements a unified client serving two audiences from a single engine:

1. **Simple Mode (Default):**
   - Designed for non-technical users recovering lost photos, documents, or memory card contents.
   - Light theme by default (`#F4F5F7` background, `#FFFFFF` surfaces).
   - Three-step guided flow: **1. Choose location → 2. Scan → 3. Recover**.
   - Zero jargon, zero scary hex codes or raw NT kernel device paths. Plain-English recoverability verdicts (`Likely recoverable`, `Partly damaged`, `Probably lost`, `Repaired`, `Experimental`).
   - Source media is sacred: Destination validation actively warns and prevents writing to the drive being scanned.

2. **Professional / Expert Mode:**
   - Forensic examiner cockpit: Live telemetry, hex view inspectors, fragment classification charts, raw device path selection, deep carving queues, cryptographic audit logs.
   - Dark theme by default (`#0B132B` / `#0E1B2B`).
   - Accessible at any time via the top-bar `Simple | Professional` toggle without losing session state.

---

## 2. Visual Design Tokens (`lib/theme/simple_theme.dart`)

Simple Mode conforms strictly to the canonical design mockups, with subtle contrast adjustments to guarantee WCAG 2.1 AA compliance (≥ 4.5:1 ratio on background and surface):

| Token Name | Hex Code | Contrast Ratio | Usage |
|---|---|---|---|
| `backgroundLight` | `#F4F5F7` | — | Window background |
| `surfaceLight` | `#FFFFFF` | — | Card, panel, and dialog surfaces |
| `borderLight` | `#D9DDE3` | — | 1 px card borders and dividers |
| `textPrimaryLight` | `#1B2733` | 13.9:1 on `#FFFFFF` | Page titles, headers, card names |
| `textMutedLight` | `#54606D` | 6.42:1 on `#FFFFFF` / 5.88:1 on `#F4F5F7` | Captions, subtitles, secondary metadata |
| `primaryLight` | `#1D5BBF` | 5.82:1 on `#FFFFFF` | Primary buttons, active tabs, selected card borders |
| `successLight` | `#256F44` | 6.11:1 on `#FFFFFF` | "Likely recoverable", "Different drive: safe" |
| `warningLight` | `#8B5100` | 6.41:1 on `#FFFFFF` | "Partly damaged", same-drive warning |
| `dangerLight` | `#B3261E` | 6.28:1 on `#FFFFFF` | Unrecoverable data, critical error banners |
| `thumbnailPlaceholder` | `#DFE6EE` | — | Skeleton thumbnail preview box |
| `brandNavy` | `#16293F` | — | Vector shield brand mark blocks |
| `brandGreen` | `#2E9A63` | — | Vector shield lit recovered block |

### Metrics & Shape
- **Corner Radii:** Buttons and text inputs: 4 px. Cards and dialogs: 6 px.
- **Borders:** Flat 1 px borders. Selected cards: 2 px primary border.
- **Typography:** Platform default font (`Segoe UI` on Windows, with `-apple-system`, `Roboto`, `sans-serif` fallbacks).
- **Tabular Numerals:** FontFeature tabular figures applied on all counters, file sizes, and ETAs.

---

## 3. Brand Assets & Custom Painters (`lib/widgets/brand_mark.dart`)

- **Mark:** CustomPainter recreating the canonical block shield:
  - ViewBox `64x72`.
  - Shield clip path: `M14 6H38L54 22V42...C58 52 46 63 32 68C18 63 6 52 6 36V14Z`.
  - File Shield mark (direction C) (rx 1) in a 3-column × 4-row grid.
  - Column 3, row 2 lit in brand green `#2E9A63`.
- **Lockup:** `AegisBrandLockup` combining the vector mark with "Aegis Recover" wordmark.
- **Windows Icon:** `assets/brand/app_icon.ico` embedding 16, 24, 32, 48, 64, 128, and 256 px frames.

---

## 4. Simple Mode Flow Architecture

```mermaid
flowchart TD
    Shell[SimpleShell] --> TopBar["Top Bar: Brand Lockup + Reassurance + Mode Toggle"]
    Shell --> Strip["3-Step Strip: 1 Choose Location · 2 Scan · 3 Recover"]
    Shell --> Body[Dynamic Step Body]

    Body --> View1["Screen 1: ChooseLocationView"]
    Body --> View2["Screen 2: ScanningView"]
    Body --> View3["Screen 3: ResultsView"]
    Body --> View4["Screen 4: DoneView"]

    View1 -->|Location selected + Start scan| View2
    View2 -->|Scan completed or Stopped| View3
    View3 -->|Recover selected files| View4
    View4 -->|Recover more| View1
```

### Screen 1: Choose Location (`lib/views/simple/choose_location_view.dart`)
- Queries `GET /api/locations` to present system drives, removable USB drives, Recycle Bin, Desktop, and custom folder picker.
- Sanitizes device paths: users see "SanDisk USB (E:)" instead of raw device paths.
- Health triage badge flags failing drives with calm guidance.
- Filter chips: Photos, Videos, Documents, Audio, Archives, Everything.

### Screen 2: Scanning (`lib/views/simple/scanning_view.dart`)
- Header card with progress percentage, bytes checked, ETA, and Pause / Stop controls.
- Left panel shows live counters per category (Found so far).
- Right panel streams discovered file thumbnails in real time.
- Bottom reassurance: "You can open and preview files while the scan keeps running."

### Screen 3: Results & Recover (`lib/views/simple/results_view.dart`)
- Left sidebar with category filters and total counts.
- Search bar filtering by file name.
- Filter chips: "All" and "Likely recoverable".
- Grid of discovered items with recoverability badges (`Likely recoverable`, `Partly damaged`, `Probably lost`, `Repaired`, `Experimental`).
- Right preview panel: Thumbnail, metadata, and plain-language explanation of recoverability.
- Action bar: Selection summary, destination drive picker, and safe-destination indicator ("Different drive: safe" in green, "Warning: same drive" in amber).

### Screen 4: Done (`lib/views/simple/done_view.dart`)
- Calm summary headline: "N files recovered to [Destination]".
- Reassurance: "Your original drive was not modified."
- Breakdown card: Fully recovered, recovered with repairs, could not recover.
- Actions: "Open folder" (primary), "Recover more", "Try a deeper scan", and quiet link "Save a verification report".

---

## 5. State Management & Riverpod Providers (`lib/providers/simple_recovery_providers.dart`)

- `appModeProvider`: Toggles between `AppMode.simple` and `AppMode.professional`.
- `simpleStepProvider`: Current step (`chooseLocation`, `scan`, `results`, `done`).
- `locationsProvider`: FutureProvider loading drives and locations from `/api/locations`.
- `selectedLocationProvider`: Currently selected drive or location.
- `selectedCategoriesProvider`: Set of enabled categories (`photos`, `videos`, `documents`, etc.).
- `activeRecoveryIdProvider`: ID of the running or completed recovery job.
- `recoveryStatusProvider`: Live progress and telemetry DTO.
- `recoveryItemsProvider`: List of discovered files and recoverability metadata.
- `selectedItemIdsProvider`: Set of file IDs checked for restoration.
- `previewItemProvider`: Currently inspected file in the results preview panel.
- `destinationPathProvider`: Selected restore destination path.
- `destinationValidationProvider`: Destination safety check result.
- `restoreResultsProvider`: Summary statistics of the finished restore operation.

---

## 6. Verification & Automated Test Coverage

- **Automated Flutter Tests (`test/`):**
  - **Widget Tests (`test/simple_mode_widget_test.dart`):**
    - ChooseLocationView rendering, location selection, and button states.
    - ResultsView category counts, file search, item selection, preview panel, list/grid toggle, sort dropdown, and "Select all likely recoverable".
    - DoneView count breakdown and reset workflow.
    - SimpleShell top bar, step strip, and mode toggle.
    - **WCAG AA Contrast Gate:** 9 automated tests verifying that all text, muted text, status, and button color pairs achieve ≥ 4.5:1 contrast against light background and white surfaces.
    - **WCAG AAA High-Contrast Gate:** 7 automated tests verifying that high-contrast theme achieves ≥ 7.0:1 contrast across all pairs.
  - **Copy-Lint Tests (`test/copy_lint_test.dart`):**
    - Enforces jargon blocklist (`LBA`, `sector`, `cluster`, `inode`, `MFT`, `carve`, `forensic`, `hex`, `magic`).
    - Enforces marketing-claim blocklist (`guaranteed`, `100%`, `always`, `never fails`, `industry-leading`, `AI-first`, `best in class`).
    - Verifies coverage of all 48 `simple.*` ARB translation keys.
  - **Result:** **37/37 passed** (clean exit code 0).
- **Backend Recovery Facade & E2E Integration Tests:**
  - 8 unit/contract tests in `tests/unit/test_simple_recovery_api.py` (locations, custom locations, health triage, recovery lifecycle, thumbnail, preview, destination safety, restore).
  - 2 end-to-end integration tests in `tests/integration/test_simple_recovery_e2e.py` (ground-truth synthetic image recovery with byte-level verification, pause/resume/cancel lifecycle, strictly unchanged source media hash per Rule #1).
  - **Result:** **10/10 passed** (exit code 0).
