# AegisRecover Demo Mode Guide

This guide describes how to run AegisRecover in interactive Demo Mode using synthetic, verifiable ground-truth evidence.

## Quick Start

Execute the automated demo runner from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1
```

## What the Demo Runner Does

1. **Synthetic Media Generation (`scripts/create_demo_image.py`):**
   Generates a dedicated synthetic media dataset in `D:\tmp\aegis_demo_media` (or user profile temp) containing known files:
   - **Intact photos:** JPEGs (`vacation_photo_01.jpg` - `05.jpg`) with known SHA-256 hashes.
   - **Damaged photo:** Corrupted/truncated JPEG (`corrupted_family_photo.jpg`) simulating missing cluster runs.
   - **Intact PDF:** `financial_statement_2026.pdf` with valid catalog and xref structures.
   - **Video clip:** `drone_footage_clip.mp4` with standard ISO BMFF boxes.
   - **Carved/unnamed files:** `unnamed_carve_0042.jpg` and `lost_cluster_block_0109.dat`.

2. **Privileged Backend Launch:**
   - Sets `AEGIS_TEST_MODE=1`.
   - Starts the FastAPI engine on `http://127.0.0.1:8002` if not already running.
   - Verifies the `/api/health` probe.

3. **Desktop Client Launch:**
   - Launches `aegis_forensic_desktop.exe` directly onto the interactive user desktop session (`WinSta0\Default`).
   - Restores window geometry within 85% of the primary monitor work area (taskbar safe, minimum 960x600).
   - Runs the 4-stage branded splash sequence ("Starting Aegis...", "Connecting to the Aegis service...", "Checking permissions...", "Looking for drives...").

## Interactive Testing Workflow

1. **Step 1: Choose Location**
   - Click **"Choose a folder..."** and browse to `D:\tmp\aegis_demo_media`.
   - Notice the system drive protection banner and low-space badge on Drive C.
   - Click **"Start scan"**.

2. **Step 2: Scanning View**
   - Observe live telemetry, category count updates (Photos, Videos, Documents), and discovered thumbnails.
   - Test the **Pause** and **Resume** buttons.

3. **Step 3: Results View**
   - Filter by category ("Photos", "Documents") or search by file name.
   - Click any item to inspect its recoverability verdict in the right-side preview panel:
     - `vacation_photo_01.jpg`: **Likely recoverable**
     - `corrupted_family_photo.jpg`: **Partly damaged**
   - Click **"Select all likely recoverable"**.
   - Select a safe destination on a different drive.
   - Click **"Recover selected"**.

4. **Step 4: Done**
   - Review recovered file counts and integrity checksums.
   - Click **"Open folder"** to view restored files.
