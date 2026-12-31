# AegisRecover: Simple Mode End-to-End Implementation Plan

**Author:** Principal Software Engineer  
**Date:** 2026-11-19  
**Status:** In Progress / Active Execution  
**Standard:** AGENTS.md Forensic Non-Negotiables & Progressive Disclosure Architecture  

---

## 1. Vision & Architecture Overview

AegisRecover delivers forensic-grade data recovery through a dual-mode presentation architecture:
- **Simple Mode (Default):** A guided three-step recovery flow designed for non-technical users recovering lost photos, documents, or personal files from drives, cards, and memory sticks. Clear visual hierarchy, plain English, zero jargon, calm utilitarian aesthetics, and zero scary errors.
- **Expert Mode:** Forensic examiners requiring raw hex views, filesystem trees, MFT records, cryptographic audit trails, and signed manifests.

Both modes sit atop a single shared engine and privileged backend service. Simple Mode interacts with the core via a dedicated **Recovery Intents Layer (Backend Facade)**, exposing friendly, safe abstractions while strictly preserving forensic guarantees (read-only media enforcement, hash chaining, and isolated worker confinement).

---

## 2. Design System & Visual Specification (Extracted from Mockups)

### Theme & Palette (Light Default)
- **Background:** `#F4F5F7`
- **Surface / Cards:** `#FFFFFF`
- **Border:** `#D9DDE3` (1px solid)
- **Text Primary:** `#1B2733`
- **Text Muted:** `#5A6673`
- **Primary Accent:** `#1D5BBF` (Interactive actions, 2px card selection border)
- **Success / Intact:** `#2E7D4F` ("Likely recoverable", "Different drive: safe")
- **Warning / Partial:** `#9A5B00` ("Partly damaged", failing drive caution)
- **Danger:** `#B3261E` (Irrecoverable errors, invalid destinations)
- **Neutral / Lost:** `#5A6673` ("Probably lost")
- **Thumbnail Placeholder:** `#DFE6EE`
- **Brand Navy:** `#16293F` (Shield blocks on light)
- **Brand Green:** `#2E9A63` (Accent block in column 3, row 2)
- **Dark Theme:** Dark navy surface `#0E1B2B`, block highlight `#EEF3FA`, adjusted contrast borders.
- **High-Contrast Theme:** WCAG AAA conforming stark boundaries for assistive accessibility.

### Shape & Geometry
- **Radii:** 4px for buttons, chips, and text inputs; 6px for cards and containers.
- **Surfaces:** Flat, 1px borders, zero gradients, zero glassmorphism, zero drop-shadow noise, zero decorative emojis. Calm, dense, utilitarian.

### Typography
- **Primary:** Segoe UI (Windows default) with system fallback stack.
- **Scales:** 26px Page Title, 18px Section Header, 14px Body, 12–13px Captions & Metadata.
- **Numerals:** Tabular figures (`fontFeatures: [FontFeature.tabularFigures()]`) for counts, percentages, LBAs, and byte sizes.

### Structure & Layout
- **Top Bar:** Wordmark/logo, reassurance label (*"Your files are only read, never changed"*), and Mode Switcher segmented control (*Simple* | *Professional*).
- **Stepping Strip:** Horizontal indicator showing `1 Choose location` → `2 Scan` → `3 Recover`.
- **Main Viewport:** Screen-specific content area.
- **Bottom Action Bar:** Reassurance tips, selection statistics, destination picker with safety validation badge, and primary action button pinned to the bottom right.

### Brand Mark & Logo Vector Spec
- ViewBox `64x72`.
- Shield clip path: `M14 6H38L54 22V42...C58 52 46 63 32 68C18 63 6 52 6 36V14Z`.
- File Shield mark (direction C) (rx=1) in 3-column x 4-row grid.
- Column coordinates: $x \in \{6.0, 24.13, 42.27\}$ (width 15.73).
- Row coordinates: $y \in \{4.0, 20.6, 37.2, 53.8\}$ (height 14.2).
- Brand navy `#16293F` for 11 blocks; column 3, row 2 lit in brand green `#2E9A63` (*"one lit block is the file that comes back"*).
- Assets located in `assets/brand/` with Windows `.ico` generation.

---

## 3. Implementation Steps & Workstreams

### Step 0: Prerequisites & Foundation Baseline
- Verify backend test suite (850 tests baseline) and frontend analyze/test baseline.
- Establish `aegis_ui` token package or library module inside `aegis_forensic_desktop` with contrast ratio unit tests.
- Recreate vector brand mark, wordmark, and app icons in `assets/brand/`.
- Set up internationalization ARB files (`intl_en.arb`, `intl_ny.arb`) and Riverpod typed providers.

### Step 1: Backend Facade for Simple Flow (The "Recovery Intents" Layer)
Develop thin, strictly typed FastAPI router in `src/service/simple_recovery_api.py` registered on the privileged service:
1. `GET /api/locations`: Enumerate logical and physical storage targets with friendly display names (`"SanDisk USB (E:)"`), capacity, free space, filesystem, removable/system/SSD flags, and synthetic locations (Recycle Bin, Desktop). Exclude raw kernel device paths from friendly fields (relegated to `expert_device_path`).
2. `POST /api/locations/custom`: Register user-selected folder path as an ad-hoc recovery location.
3. `POST /api/locations/{id}/health`: Pre-scan triage checking read reliability and partition sanity; returns `ok` | `warning` | `blocked`.
4. `POST /api/recoveries`: Launch recovery with `{location_id, categories[], depth}`. Automatically sequences filesystem parsing, quick carving, and deep carving. Returns `recovery_id`.
5. `GET /api/recoveries/{id}`: Pollable status containing stage, percent, bytes scanned, ETA, per-category counts.
6. `GET /api/recoveries/{id}/events`: WebSocket stream broadcasting batched progress updates ($\le 4$ msgs/sec).
7. `POST /api/recoveries/{id}/pause`, `/resume`, `/cancel`, and `GET /api/recoveries?state=INTERRUPTED`.
8. `GET /api/recoveries/{id}/items`: Unified deduplicated item list combining filesystem entries and carved files. Provides friendly display name (e.g. `"Photo 0023.jpg"` from EXIF), category, size, dates, original path, recoverability enum (`INTACT`, `PARTIAL`, `METADATA_ONLY`, `LIKELY_ERASED`), plain-English reason, and expert details.
9. `GET /api/recoveries/{id}/items/{item}/thumbnail` & `/preview`: Confined thumbnail extraction inside sandbox worker with bounded resolution.
10. `POST /api/recoveries/{id}/destination/validate`: Refuses writes to source drive/volume; validates free space, write permissions, and warns on system drive.
11. `POST /api/recoveries/{id}/restore`: Restores selected files, computes target hashes, preserves timestamps, prevents collisions, and logs to forensic audit trail.
12. Backend test suite covering contracts, e2e synthetic image recovery, destination refusal, and path sanitation.

### Step 2: Screen 1 — Choose Location (Mockup 1)
- Grid of interactive location cards (C:, D:, USB E:, Recycle Bin, Desktop, "Choose a folder...").
- Active selection styling (2px primary blue border, "Selected" indicator).
- "What are you looking for?" checkbox chips (Photos, Videos, Documents, Audio, Archives, Everything).
- Smart guardrail banners: System drive warning, SSD/TRIM caution, health check warnings.
- Drag-and-drop disk image support (.dd, .img, .raw, .001).
- Bottom tip and "Start scan" action button (enabled only when location and category selected).

### Step 3: Screen 2 — Scanning (Mockup 2)
- Top summary card: Target name, stage indicator ("Quick scan", "Deep scan · 38%"), progress bar, Pause/Stop controls, elapsed/ETA telemetry.
- Left category counter panel ("Found so far").
- Right virtualized thumbnail card grid with newest-first ordering and memory-capped caching.
- Reassurance banner and early "Recover" activation.
- Interruption handling, background scanning survival, and graceful disconnect messaging.

### Step 4: Screen 3 — Results and Recover (Mockup 3)
- Left navigation pane: Category breakdown with counts and state filters.
- Top toolbar: Search input, filter buttons ("All", "Likely recoverable"), sort order, grid/list view switcher.
- Result cards: Visual thumbnail, filename, status badges (`Likely recoverable` in green, `Partly damaged` in orange, `Probably lost` in muted gray, `Repaired` tag, `Experimental` tag).
- Selection mechanics: Per-card checkboxes, shift-click range selection, select-all shortcuts.
- Right preview panel: High-resolution preview, metadata inspection, plain-language explanation, "Show technical details" progressive disclosure toggle, and "Try to repair" action.
- Action bar: Selection summary (`"12 files selected · 38.4 MB"`), validated destination dropdown (`"Different drive: safe"`), and primary "Recover selected" button.
- Comprehensive empty-state guidance when zero files are recovered.

### Step 5: Screen 4 — Done (Calm Summary)
- Recovery completion report: Summary count and target destination path.
- Breakdown: Fully recovered, recovered but damaged, failed files with plain reasons.
- Action controls: "Open folder", "Recover more", "Try a deeper scan", and quiet professional link "Save a verification report".
- Clean handling of partial recovery, disk-full conditions, and audit trail confirmation.

### Step 6: Accessibility, Language & Automated Verification
- Internationalization ARB keys under `simple.*`.
- Full keyboard traversal and semantics labels for screen readers.
- 150% and 200% font scaling tests without layout clipping.
- Automated widget tests for all four screens.
- Full end-to-end integration test from synthetic image scan to byte-level restored file verification.
- Comprehensive usability testing script (`docs/usability-test.md`).

---

## 4. Verification & Gate Checks
- Backend unit and contract tests: 100% pass on all new endpoints.
- Flutter analyze: Zero warnings, zero errors.
- Flutter test suite: 100% pass across widget and integration tests.
- Visual alignment report comparing implementations with mockups.
