# Plan: Desktop Polish, Startup Sequence, and Robust Layouts

**Goal:** Turn AegisRecover desktop into a production-grade desktop application: flawless window sizing & DPI behavior, no layout clipping or overflow at any resolution/scaling, robust startup/splash sequence, interactive feedback on all controls, full zero-issue analyzer cleanliness, and regression test suites.

## 1. Window & DPI Architecture (Step 1)
- **Manifest & DPI:** Check `windows/runner/runner.exe.manifest` for `PerMonitorV2` DPI awareness.
- **Window Sizing & Geometry Persistence:**
  - Query primary monitor work area (via Windows API / `screen_retriever` / `window_manager`).
  - Target initial size: 85% of work area, clamped between 960x600 and monitor work area, centered.
  - Geometry persistence in settings (shared preferences / JSON config): `window_x`, `window_y`, `window_width`, `window_height`, `is_maximized`.
  - Validate saved rect intersects with active monitors before restoring; if off-screen (disconnected monitor), fallback to centered 85% work area.
- **Native Window Initialization & Anti-Flash:**
  - Native window background set to `#F4F5F7` (or dark theme background in dark mode) in Win32 registration.
  - Window starts hidden (`WS_VISIBLE` off), configures size and position, then reveals cleanly via `waitUntilReadyToShow` without white flash.
- **Dark Edge Strips Root Cause:**
  - Inspect `windows/runner/win32_window.cpp` and `flutter_window.cpp`. The dark strips on left/bottom are typically caused by `DWMWA_USE_IMMERSIVE_DARK_MODE` being set unconditionally or `SetWindowCompositionAttribute` / DWM margins not matching client area, or window borders being drawn outside monitor bounds. We will ensure the window style, DWM attributes, and client rect calculations are strictly aligned with standard Win32 desktop applications.

## 2. Layout Robustness & The 6 Observed Defects (Step 2)
- **Defect 1 (Bottom Action Bar Clipped):**
  - Refactor all Simple Mode screens (`LocationView`, `ScanningView`, `ResultsView`) to use:
    - Fixed top bar
    - Fixed step strip
    - `Expanded` + `SingleChildScrollView` / `CustomScrollView` for content
    - Fixed bottom action bar (always inside viewport, never scrolled off)
- **Defect 2 (Toggle Floating Mid-Right):**
  - Fix top bar layout in `SimpleShell` / `TopBar`: wrap title/branding on left, `Spacer()`, and place `AppModeToggle` at the trailing edge with standard padding.
- **Defect 3 (Missing "Choose a folder..." card):**
  - Add "Choose a folder..." card to `LocationView` with folder icon, subtitle "Search one specific place", file_picker integration calling backend `POST /api/locations/custom`.
- **Defect 4 (Red dot on Local Disk C:):**
  - Inspect `LocationCard`. If it's a warning for low free space (< 5 GB or system drive), replace with an accessible, labeled badge / warning banner with icon + plain language: "Only X GB free. Save recovered files to a different drive."
- **Defect 5 (Dark edge strips):**
  - Fix native frame & client rect calculation in `win32_window.cpp` and window manager options.
- **Defect 6 (No startup experience):**
  - Implement full splash/startup workflow in Step 3.
- **Layout Breakpoints & Reflow:**
  - Location cards grid: 3 columns (width >= 1100), 2 columns (width >= 700), 1 column (< 700).
  - Results view: reflow grid items and make preview panel collapsible / drawer below 1100px.
- **Overflow Regression Test Matrix:**
  - Automated test runner testing every screen (Location, Scan, Results) x 6 resolutions (960x600, 1024x768, 1280x720, 1366x768, 1920x1080, 2560x1440) x 3 text scales (1.0, 1.5, 2.0) x 3 themes (light, dark, high-contrast) asserting zero RenderFlex overflow and action bar fully inside viewport.

## 3. Startup Sequence & Splash Screen (Step 3)
- Branded splash widget with deep navy background `#0F1F33`, 168px circular badge with 3px animated progress ring, Aegis mark, "Aegis Recover", "DATA RECOVERY", live status text, 390x6px progress bar.
- Real 4-step initialization:
  1. "Starting Aegis..." (settings, theme, token path)
  2. "Connecting to the Aegis service..." (health check)
  3. "Checking permissions..." (token/role verification)
  4. "Looking for drives..." (GET /api/locations)
- Minimum 600ms display to prevent jarring flash.
- First-run welcome dialog: "Aegis only reads your drives...", "Pick a place...", "Preview files..." with "Got it" + "Do not show again".
- Golden test and failure state tests.

## 4. Real App Interaction Verification (Step 4)
- Hover, focus rings, selected states (2px primary border + "Selected" label) on cards and chips.
- Toggling chips ("Everything" selects/deselects all).
- Start scan navigation, live event streaming, pause/stop, results preview, restore flow.

## 5. Demo Mode & Screenshot Tooling (Step 5)
- `scripts/run_demo.ps1` to create synthetic disk image with varied files and launch backend in demo mode.
- `Ctrl+Shift+P` screenshot shortcut in debug/profile builds using `RepaintBoundary`.
- Headless golden tests with bundled fonts.

## 6. Analyzer Cleanliness & Technical Debt (Step 6)
- Fix all 148 issues in `dart analyze` (including 19 warnings in Professional-mode files and 129 deprecated `withOpacity` calls).
- Implement cheap Simple Mode gaps (system drive & SSD/TRIM banners, drag-and-drop, honest empty states, background-scan prompt on close).
- Benchmark 100k-item performance.
- Write `docs/plans/aegis-ui-extraction.md`.
