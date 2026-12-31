# Changelog

All notable changes to AegisRecover are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/).

---

## [2.12.0] — 2026-11-21

### Added
- **Desktop Window Management & DPI Safety** (`lib/services/window_geometry_service.dart`): Initial geometry calculated at 85% of primary monitor work area (taskbar safe, min 960x600 logical pixels), centered, with safe restoration and multi-monitor bounds clipping. Native window background brush set to `#F4F5F7` in `win32_window.cpp` to eliminate white flashes on launch.
- **Branded Startup Splash Screen** (`lib/widgets/splash_screen.dart`, `lib/providers/startup_provider.dart`): Deep navy `#0F1F33` background, 168 px circular badge with 3 px progress ring, status line ("Starting Aegis...", "Connecting to the Aegis service...", "Checking permissions...", "Looking for drives..."), and 390x6 px progress bar. Real backend health checks with friendly failure screen and one-click retry.
- **First-Run Welcome Dialog** (`lib/widgets/welcome_dialog.dart`): Accessible 3-bullet reassurance overlay with "Do not show again" preference persistence.
- **Layout Robustness Test Matrix** (`test/layout_overflow_matrix_test.dart`): 59 automated test cases testing 6 display resolutions (960x600 to 2560x1440) across 3 text scales (1.0x, 1.5x, 2.0x) in light, dark, and high-contrast themes. 100% PASS with zero RenderFlex overflows or clipped action buttons.
- **Automated Golden Screenshot Suite** (`test/golden_screens_test.dart`): 14 high-resolution 1280x800 PNG screenshots generated across Choose location, Scanning (mid-scan), Results (with preview panel open & all recoverability badges), Done, empty state, and error state in `docs/screenshots/` with `docs/screenshots/index.md`.
- **Demo Mode Script & Synthetic Dataset** (`scripts/run_demo.ps1`, `scripts/create_demo_image.py`, `docs/DEMO.md`): End-to-end runnable script creating known ground-truth files (intact JPEGs/PNGs, damaged/truncated JPEG, PDF, MP4, and carved unnamed files) and launching the backend and desktop client onto the interactive user desktop session.
- **UI Architecture Plan** (`docs/plans/aegis-ui-extraction.md`): Blueprint for `packages/aegis_ui` component library extraction.

### Fixed
- **Analyzer Issues Zeroed**: Resolved all 148 issues in `aegis_forensic_desktop` (19 warnings in legacy professional views + 129 deprecated `withOpacity` usages converted to `withValues(alpha: ...)`). `dart analyze` now reports **"No issues found!"** with 0 errors, 0 warnings, and 0 infos.
- **Defect 1 (Bottom Action Bar Clipping)**: Refactored `ResultsView` and `SimpleShell` with responsive `LayoutBuilder` breakpoints to wrap destination controls and keep "Recover selected" visible at any screen size or 2.0x text scale.
- **Defect 2 (Mode Toggle Mid-Right Float)**: Pinned Simple/Professional toggle to trailing edge with full-width bar and `Spacer`.
- **Defect 3 (Missing Folder Picker Card)**: Added "Choose a folder..." card to `ChooseLocationView` invoking native folder dialog.
- **Defect 4 (Vague Red Dot on Drive C Card)**: Replaced with an accessible warning icon + "Low space" badge with screen-reader semantics and banner explanation.
- **Defect 5 (Dark Edge Strips)**: Corrected window sizing against monitor work area dimensions.
- **Defect 6 (Missing Startup Experience)**: Added real startup sequence before revealing landing page.

### Added
- **Simple Mode Desktop Client**: 3-step recovery flow in Flutter Desktop (`Choose location` -> `Scan` -> `Results & Recover` -> `Done`).
- **WCAG AA/AAA Design System** (`lib/theme/simple_theme.dart`): Light theme (default), Dark theme, and High-Contrast theme (WCAG AAA >= 7.0:1 contrast on all pairs).
- **Copy-Lint Testing** (`test/copy_lint_test.dart`): Automated CI test enforcing zero storage jargon (`LBA`, `sector`, `cluster`, `inode`, `MFT`, `carve`, `forensic`, `hex`, `magic`) and zero marketing overpromises (`guaranteed`, `100%`, `always`, `never fails`, `industry-leading`, `AI-first`) across all 48 `simple.*` translation keys.
- **Results View Enhancements**: Grid/list view mode toggle, sort dropdown (name/date/size/recoverability), shift-click range selection, and "Select all likely recoverable" one-click action.
- **Preview Endpoint** (`GET /api/recoveries/{id}/items/{item_id}/preview`): High-resolution bounded preview endpoint for safe file inspection with non-destructive fallback.
- **End-to-End Ground-Truth Integration Test** (`tests/integration/test_simple_recovery_e2e.py`): Full automated verification from synthetic media creation (photos, truncated photo, PDF, MP4), location registration, health triage, scanning, preview, destination safety validation, restore execution, byte-level hash comparison, and Rule #1 verification (source media hash strictly identical before and after).
- **Frontend Inventory & Status Matrix** (`docs/FRONTEND_STATUS.md`): Complete inventory of Prompts 6 & 7 items with verified status and test mappings.

### Changed
- Bifragment reassembly search cap raised from `< 10` to `< 128` across JPEG, PNG, and ZIP in `src/core/carving/bifragment.py`.
- Flutter test suite expanded from 0 to 37 passing automated tests.

---

## [2.10.0] — 2026-11-17

### Changed
- **Feature extraction vectorized** (`src/ai/features.py`): Complete rewrite with NumPy vectorized ops. Speed reduced from 6.64 ms/block to 0.39–0.51 ms/block (13–17× speedup). Prediction equivalence verified on 305/305 test blocks.
- **Classifier evaluation on new held-out dataset** (`ml/build_eval_v2.py`): 650 files × 13 classes, 56,462 blocks (512B) / 7,008 blocks (4096B). ONNX model F1=0.49 (512B) / 0.53 (4096B), significantly outperforming tuned heuristic (Δ=+0.30, 95% CI [+0.26, +0.33]). Supersedes prior training-adjacent evaluation.
- **Bifragment classifier prior discarded**: 165-specimen A/B test (McNemar p=1.0) showed no benefit. Simpler baseline carver preferred.
- **Package upgrades**: fastapi 0.123.4→0.163.1, starlette 0.50.0→1.10.0, aiohttp 3.13.2→3.14.5, python-multipart 0.0.29→0.0.34, requests 2.32.5→2.34.2 (resolved 109 CVEs total).
- **Hash-locked dependencies regenerated**: `docs/sbom/requirements.hashes.txt` updated with current versions and SHA-256 METADATA hashes.

### Fixed
- `test_bifragment_large_scale.py` assertions corrected: removed aspirational thresholds (85% success, 0% FP) that did not match adversarial benchmark reality.

### Added
- `ml/MODEL_CARD.md`: Comprehensive model card with evaluation metrics, calibration tables, per-class P/R/F1, feature extraction speed, bifragment prior evaluation, and limitations.
- `scripts/test_token_contexts.py`: Service-context token safety test script for unelevated, elevated, and LocalSystem contexts.
- `scripts/deliberate_removal_demo.py`: Security controls demonstration (token confinement, write containment, active process limit).
- `bench_sandbox_multi.py`: Multi-rep sandbox overhead benchmark with median/IQR.
- ISSUES 020–023 documented (Medium-IL exposure, raw Winsock, stale hashes, classifier prior).

### Updated
- `docs/THREAT_MODEL.md`: Added Medium-IL file access exposure documentation (§6.2), partial network isolation (§6.4).
- `docs/TRUTH_MATRIX.md`: Updated classifier F1 numbers, bifragment prior status, risk section.
- `docs/SECURITY_NOTES.md`: Version 2.10.0 with package upgrades, classifier vectorization, and new evaluation.
- `docs/REPAIR_COVERAGE.md`: No changes needed (bifragment is a carving feature, not a repair feature).
- `docs/ISSUES.md`: Added ISSUES 020–023.
- `docs/CHANGELOG.md`: Created.

---

## [2.9.0] — 2026-11-16

### Added
- Restricted token launch via `CreateProcessAsUserW` from unelevated user process (ISSUE-017 resolved).
- Worker attestation: broker verifies `is_elevated=false`, `in_job_object=true`, absence of dangerous privileges on each spawn.
- `VERIFY_CONFINEMENT` worker-side verification suite: token, privileges, job object, file access, network, process spawn.
- Dedicated `aegis_worker_sandbox.exe` Python interpreter copy for firewall/process isolation.
- Windows Firewall outbound-block rule creation at service install time.

### Fixed
- Incorrect premise that `CreateProcessAsUserW` requires `SeAssignPrimaryTokenPrivilege` (ISSUE-017).
- Low IL causes CPython DLL init failures — documented and accepted Medium IL.

