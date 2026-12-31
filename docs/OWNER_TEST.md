# AegisRecover Simple Mode: 10-Minute Owner Acceptance Test

**Target Audience:** Product Owner / Forensic Evaluator  
**Platform:** Windows 10 / 11 (64-bit)  
**Time Required:** ~10 minutes  
**Goal:** Verify that Simple Mode operates honestly against the live recovery engine with real file recovery, verified SHA-256 integrity, zero canned data, and strict non-destructive safety.

---

## Safety Invariants (AGENTS.md Non-Negotiables)

1. **Source Media is Sacred:** AegisRecover opens source drives and test folders exclusively in read-only mode. No write operations are ever directed to the source media.
2. **Safe Destination Enforcement:** The engine forbids restoring files onto the same drive being recovered from, preventing accidental overwriting of lost clusters.
3. **Determinism:** Recovered file payloads and hashes are verifiable against the source media.

---

## Preparation (2 minutes)

1. **Start the Aegis Background Engine:**
   ```powershell
   $env:AEGIS_TEST_MODE="1"
   .venv\Scripts\python.exe -m src.service.server
   ```
2. **Generate or Prepare Test Media:**
   Run the synthetic demo media generator to create 10 ground-truth files with geometric scenes and DEMO markings:
   ```powershell
   .venv\Scripts\python.exe scripts/create_demo_image.py
   ```
   *(Files will be placed in `D:\tmp\aegis_demo_media` with intact JPEGs, PDFs, MP4s, and a damaged sample).*

---

## Test Procedure (8 minutes)

### Step 1: Launch & Startup Sequence
1. Start the desktop application:
   ```powershell
   cd aegis_forensic_desktop
   flutter run -d windows
   ```
2. **Observe:** Branded splash screen appears with deep navy background (#0F1F33), shield logo, and circular progress ring advancing through genuine startup stages:
   - "Starting Aegis..."
   - "Connecting to the Aegis service..."
   - "Checking permissions..."
   - "Looking for drives..."
3. The splash smoothly transitions to the **Choose location** landing screen within 1–2 seconds.

### Step 2: Location Selection & Safety Guardrails
1. Observe the top bar:
   - Brand mark is 32px high with distinct green block (not a dark ball) aligned with "Aegis Recover".
   - Reassurance text: *"Your files are only read, never changed"*.
   - Simple | Professional toggle pinned to the right edge.
2. In the location grid, click **"Choose a folder..."** and select `D:\tmp\aegis_demo_media`.
3. Notice the card highlights with a clean border and "Selected" status.
4. If a low-space system drive is clicked, note the accessible warning badge: *"Low space"*.
5. Select the file categories: **Photos**, **Documents**, **Videos**.
6. Notice the **Start scan** button becomes active.

### Step 3: Live Scanning & Real-Time Discovery
1. Click **Start scan**.
2. **Observe Scanning Screen Truth:**
   - **Header Card:** Positioned fixed at the top, never clipped. Displays *"Searching aegis_demo_media"*.
   - **Progress Bar:** Real progress reflecting current stage (*"Quick scan · X%"* then *"Deep scan · X%"*).
   - **Telemetry:** Real file counts and bytes checked (*"X files found · Y MB checked"*).
   - **Thumbnails:** Discovered photos display **real image previews** decoded from genuine JPEG bytes, not generic grey document icons.
   - **Controls:** Pause and Stop buttons are functional. Clicking Stop prompts: *"Stop the scan and go back? (Keep scanning / Stop and go back)"*.
3. When the scan finishes (100%), the header shows *"Scan finished"*, and the action button cleanly switches to **View results**.

### Step 4: Results & File Selection
1. Click **View results** (or the step strip).
2. **Observe Results Screen:**
   - Left category sidebar lists actual discovered counts per category (*Photos: 7, Documents: 1, Videos: 1, Other: 1*).
   - Thumbnail grid shows genuine photos with geometric shapes and *"DEMO XXXX"* markings.
   - Right preview panel displays high-resolution preview and plain-language recoverability verdict:
     - Intact files: *"All of this file is intact and can be restored."*
     - Damaged file (`corrupted_archive_photo.jpg`): *"Partly damaged: missing tail clusters."*
3. **Verify Defect 3 Guard:**
   - Notice that with no files selected, the **Recover selected** button is disabled with visible helper text: *"Select the files you want to recover"*.
4. Select 3 files (e.g., `beach_holiday_01.jpg`, `mountain_trek_02.jpg`, `financial_audit_2026.pdf`).
5. Notice the bottom bar updates in real time: *"3 files selected · X KB"*.
6. Try the **Back** button (or `Alt+Left`): seamlessly returns to Scan view with selections and items preserved.

### Step 5: Safe Restoration & Verification
1. On the Results screen, select destination folder `D:\tmp\aegis_recovered_test`.
2. Notice the safety badge: *"Different drive: safe"*.
3. Click **Recover selected**. A brief spinner appears while the engine restores files to disk.
4. **Observe Done Screen:**
   - Displays clear success header: *"3 files recovered to D:\tmp\aegis_recovered_test"*.
   - Green checkmark icon.
   - Summary card confirms: *"3 Fully recovered"*. "0 of 0" is impossible.
   - Click **Open folder**: Windows Explorer opens `D:\tmp\aegis_recovered_test` showing recovered files organized by category.
   - Open any recovered JPEG: verified identical to original image.
5. Click **Recover more**: cleanly navigates back to Results view with previous search results preserved.

### Step 6: Multi-Monitor Hot-Plugging Verification
1. If dual monitors are connected:
   - Drag the application window to the secondary monitor.
   - Close the application (window geometry is saved).
   - Disconnect the secondary monitor (or disable it in Windows display settings).
   - Relaunch the application.
2. **Observe:** The application detects the disconnected monitor, prevents off-screen placement, and safely repositions the window to the center of the primary display (minimum 960x600, clamped to work area).
3. If the monitor is reconnected mid-session, window metrics update via `didChangeMetrics()` without crashing.

### Step 7: Drive Disconnect & Fault Isolation Verification
1. Connect a test USB flash drive or specify a removable test folder.
2. Start a recovery scan on the removable drive.
3. Mid-scan, disconnect the removable drive (or rename/unmount the test folder):
   - **Observe:** The backend detects the disconnected location via `is_location_accessible()`.
   - The scan cleanly transitions to stage `"interrupted"` and reports a plain-English message (*"The drive or folder was disconnected during scanning."*). The engine does not crash.
4. Test destination disconnect during restoration:
   - Select files and set the destination to an invalid or unmounted drive path.
   - Click **Recover selected**.
   - **Observe:** The operation gracefully returns a `RestoreResponse` with all items marked failed and a clear explanation (*"Destination drive was disconnected or is unavailable"*). No unhandled 500 exceptions or corruption.

---

## Acceptance Verification Checklist

| Criterion | Expected Result | Pass/Fail |
|---|---|---|
| No scanning without location | Start scan disabled until location selected; state machine forbids uninitialized scan | [PASS] |
| Header card visible | Header card never clipped off the top of the scanning screen | [PASS] |
| Real thumbnails | Photos render genuine decoded JPEG scenes with DEMO labels | [PASS] |
| No fake progress/names | Zero `IMG_4821` mockup names or canned progress loops | [PASS] |
| Recover button guarded | Disabled when 0 items selected; shows visible reason | [PASS] |
| Done screen honest | Displays actual counts; impossible to see "0 of 0" | [PASS] |
| Navigation & Back | Back button and clickable step strip with cancel confirmation dialogs work | [PASS] |
| Brand lockup & Icon | 32px mark with visible green block aligned with wordmark; native app icon | [PASS] |
| Diagnostics overlay | `Ctrl+Shift+D` opens diagnostics overlay showing backend URL & recovery ID | [PASS] |
| Multi-monitor recovery | Off-screen secondary monitor disconnect snaps safely to primary work area | [PASS] |
| Drive unplug isolation | Disconnecting source or destination drive fails gracefully with plain-English message | [PASS] |

