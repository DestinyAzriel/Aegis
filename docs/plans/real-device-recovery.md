# Real-Device Recovery Proof & Simple Mode Flow Corrections Plan

**Status:** Active — Part A (P0) first; Part B strictly gated behind A6  
**Created:** 2026-12-02  
**Rules:** `AGENTS.md`, Evidence Rule (`PASS | FAIL | DOWNGRADED | PENDING-needs-elevation | PENDING-needs-owner-hardware`), strict `ReadOnlyMedia` choke point (`tests/security/test_no_direct_media_open.py`), no synthetic claims, never write `"none"` under risks.

---

## Execution Order & Gate

1. **PART A (P0 — Core Recovery Promise):** `A1 -> A2 -> A3 -> A4 -> A5 -> A6`.  
   All UI layout work (Part B) and Professional Mode work stay paused until A6 is measured and passes (or hardware/elevation-only checks are explicitly marked `PENDING-needs-elevation` / `PENDING-needs-owner-hardware` with exact owner commands).
2. **PART B (Simple Mode Layout & Messaging Corrections):** `B1 -> B2 -> B3 -> B4`.  
   Started **only** after the A6 gate passes.

---

## Part A: Real-Device Recovery Proof (P0)

### A1. Instrumentation Before Fixing (`Scan Trace` & OS-Listing Audit)
- **Scan Trace (`src/service/simple_recovery_api.py` + Simple Mode Debug Panel):**
  - Emit a structured `scan_trace.json` per recovery job (persisted under the recovery scratch/case directory and exposed via `GET /api/recoveries/{recovery_id}/trace`, surfaced cleanly in the Simple Mode diagnostics/debug panel; **never** containing raw file contents or secrets).
  - Fields recorded per stage:
    - Exact device/volume path opened (`media_target`, `location_id`, `location_type`, `expert_path`), access mode (`READ_ONLY` via `open_media`), open result, and Windows Win32 error code if denied.
    - Elevation status (`ctypes.windll.shell32.IsUserAnAdmin()`).
    - Sector size (`sector_size`, `physical_sector_size`) and geometry/total size.
    - Partition table scheme detected (`GPT` / `MBR` / `VBR` / `Unknown`) and entries (`start_sector`, `size_sectors`, `type`).
    - Filesystem type & confidence per partition (`NTFS`, `EXFAT`, `FAT32`, `FAT16`, `FAT12`, etc.).
    - Filesystem walk telemetry: `allocated_nodes`, `deleted_nodes`, `orphan_nodes`, `corrupted_nodes`, and for FAT/exFAT specifically: `dir_entries_seen`, `deleted_entries_seen`, `lfn_assembled`, `lfn_checksum_mismatches`, `exfat_entry_sets_seen`, `exfat_no_fat_chain_entries`, `allocation_bitmap_bytes`.
    - Carve ranges computed (`start_byte`, `length_bytes`, `effective_mode`, `notes`) and why.
    - `bytes_scanned` per stage (`quick_scan`, `deep_scan`).
    - Artifact counts produced per source (`fs_allocated`, `fs_deleted`, `fs_orphan`, `recycle_bin`, `carved`).
    - Any fallback taken (`fallback_reason`), and counts removed/grouped by filters and deduplication (`hidden_allocated`, `matched_existing_duplicates`, `hidden_fragments`, `hidden_only_likely`).
- **OS File API Grep Audit:**
  - Grep `src/` for `iterdir`, `os.walk`, `listdir`, `scandir`, `glob`, `rglob` and document each caller in this report.
  - Eliminate silent fallback to OS `iterdir()` on any drive location or volume root (e.g., `E:\` picked via "Choose a folder..."). If raw drive/volume access fails or is denied, fail loudly with plain-language guidance to run the Aegis service as Administrator.

### A2. Reproducing Media & Real Hardware Imaging Scripts
- **`scripts/make_windows_fixtures.ps1`** (for elevated PowerShell on Windows):
  - Uses native Windows `New-VHD` / `diskpart` + `Format-Volume` to build three `512 MB` `.vhdx` disks formatted **FAT32**, **exFAT**, and **NTFS** (plus a fragmented/partially-overwritten secondary fixture).
  - Populates each volume with 40+ realistic files (varied JPEGs, PDFs, Office DOCX/XLSX, ZIP, MP4, small/large sizes, nested subfolders, long and Unicode filenames), records pre-deletion SHA-256 manifest JSON (`tests/real/manifests/`), deletes ~50% with permanent delete (and for NTFS also tests normal delete + Recycle Bin + emptied Recycle Bin), dismounts and detaches.
  - Excludes `.vhdx` binaries via `.gitignore`; commits scripts and manifests only.
- **`tests/real/test_windows_fixtures.py`**:
  - Attaches / opens `.vhdx` images read-only (via VHD mount / raw sector offset reader or physical attach when elevated) and drives the **real Simple Mode facade** (`POST /api/locations/custom`, `POST /api/recoveries`, `GET /api/recoveries/{id}`, `GET /api/recoveries/{id}/items`, `POST /api/recoveries/{id}/restore`, `GET /api/recoveries/{id}/trace`).
  - Measures and asserts per filesystem: recall of deleted non-overwritten files, SHA-256 hash identity, precision, and zero live allocated files reported as deleted.
  - If running non-elevated where VHD creation/attach requires Admin, marks live VHDX creation/attach cleanly as `PENDING-needs-elevation` with exact Admin PowerShell command.
- **`scripts/image_usb.ps1`**:
  - Takes a raw read-only sector image (`PhysicalDriveN` or volume) through Python's `open_media()` (`ReadOnlyMedia` choke point), computes full SHA-256 of source & `.img`, and writes a metadata + hash manifest alongside the image.

### A3. Root-Cause Diagnosis & Core Engine / Facade Fixes
Candidate failure points identified from initial static inspection and live diagnostic on `\\.\E:` (to be trace-confirmed and fixed with regression tests written first):
1. **Volume length vs physical disk length (`src/core/media/physical.py`):** `PhysicalDriveMedia._query_geometry()` queries `IOCTL_DISK_GET_DRIVE_GEOMETRY_EX` first, which on logical volume handles (`\\.\E:`) can return underlying whole-disk geometry rather than volume length (`IOCTL_DISK_GET_LENGTH_INFO`), causing reads near the tail (`backup GPT`) to stall or fail.
2. **Partition table misdetection on volume VBR (`src/core/partition.py` & `src/service/simple_recovery_api.py`):** Sector 0 of a formatted volume (`\\.\E:`) is a filesystem VBR (`0x55AA` at 510), causing `parse_gpt`/`parse_mbr` to seek the tail or misparse boot-code bytes as MBR/extended partition entries. Detect filesystem boot sector at LBA 0 when probing raw volumes / superfloppies.
3. **Volume root via "Choose a folder..." (`src/service/simple_recovery_api.py`):** Selecting `E:\` via folder picker registers `CUSTOM_FOLDER`, `_resolve_media_target()` returns `None`, and `_inject_discovered_item()` runs `Path("E:\\").iterdir()`, listing **already-existing allocated files** as "recoverable".
4. **Silent `AccessDenied` mask & Recycle Bin confusion (`src/service/simple_recovery_api.py` + `scanning_view.dart`):** When `open_media()` hits `AccessDenied`, `simple_recovery_api.py` marks `stage="completed"`, dumps `C:\$Recycle.Bin`, and `ScanningView` ignores `status.errors` when `stage=="completed"`. Must fail loudly with plain-language Admin instruction.
5. **exFAT & FAT32 deleted entry / data run recovery (`src/core/filesystems/fat/parser.py`, `exfat.py`, `directory.py`, `bpb.py`):**
   - Inspect `exFAT` `NoFatChain` flag (`0x02`) on deleted and allocated directory entry sets: FAT table entries are unused/zeroed for `NoFatChain=1`, so `walk_cluster_chain` yields only 1 cluster instead of contiguous `[start_cluster .. start_cluster + needed_clusters - 1]` validated against the exFAT Allocation Bitmap!
   - Check directory cluster walking (`_visited_dirs` unused bug, exFAT `NoFatChain` subdirectories, exFAT Up-Case / Allocation Bitmap cluster parsing, FAT32 cluster heap & LFN checksum/multi-slot sequences, deleted subdirectory recursion if safe/bounded).
6. **NTFS MFT & `$Recycle.Bin` parsing (`src/core/filesystems/ntfs/` & `simple_recovery_api.py`):** Verify Windows-formatted NTFS `$MFT` fixup/USA handling, fragmented `$MFT` data runs, deleted MFT records (`flags & 1 == 0`), `$I`/`$R` Recycle Bin pairing, and emptied `$Recycle.Bin` deleted MFT records.
7. **Unallocated carving & dedup (`src/core/carving/unallocated_map.py`, `engine.py`, `simple_recovery_api.py`):** Ensure `FS_AWARE` excludes only `ALLOCATED` file runs (never `DELETED` file clusters), supports exFAT/FAT32 `NoFatChain` allocated spans so real allocated clusters are known accurately without false exclusion, ensures carving runs across real volumes cleanly with OOXML (`.docx`/`.xlsx`/`.pptx`) subtype detection, and never silently hides carved/deleted items behind existing live files in dedup.

### A4. Simple Mode Product Behaviour
- **Deleted-only by default:** Backend + UI show `DELETED` / `ORPHAN` / `CORRUPTED` / `CARVED` items by default (`include_existing=false`). Live existing files (`ALLOCATED`) are hidden unless the user explicitly enables **"Also show files that still exist"** (off by default). Category counts and headline counts reflect deleted/lost files only.
- **Recycle Bin grouping:** Show two clearly labelled groups (**"In the Recycle Bin"** with `$I` original names/paths, and **"Emptied from the Recycle Bin"** from deleted FS/MFT records pointing into `$Recycle.Bin`), plus a clear note explaining files deleted from USB drives skip the Recycle Bin.
- **Carved names & matched-existing transparency:** Carved items without FS names get clean user-friendly names (`Recovered Photo 001.jpg`, `Recovered Document 002.pdf`) + validated previews; duplicates matching files that still exist on the drive are surfaced cleanly via `"N matched files that still exist"` with a toggle/view action rather than silently dropped.
- **Honest breakdown summary line:** `"Found X deleted files (Y filesystem entries, Z recovered from raw data)"` (internal `simple.*` strings lint-clean — zero storage jargon where banned by `copy_lint_test.dart`).

### A5. Reference Tool Comparison
- **`scripts/compare_with_reference.ps1`** & **`docs/REFERENCE_COMPARISON.md`**: Compare Aegis recovered manifest vs exported CSV/JSON/folder output from a reference tool (name, size, SHA-256), breaking down *Both*, *Reference only*, *Aegis only*, and classified miss causes (*fragmented*, *overwritten*, *unsupported format*, *parser gap*). No reference code, assets, or branding copied.

### A6. Acceptance Gate
- All FAT32, exFAT, NTFS fixture runs achieve `>= 90%` recall of deleted non-overwritten files with matching SHA-256 hashes and `0` live files reported as deleted (with exact measured tables in report + updated `docs/TRUTH_MATRIX.md`, `docs/CARVING_COVERAGE.md`, `docs/FRONTEND_STATUS.md`, `CHANGELOG.md`).
- Secondary fragmented/partially overwritten fixture recall reported honestly and separately.
- Whole-project analyzer zero (`dart analyze`), full Flutter + pytest suites green, `test_no_direct_media_open.py` green.
- **GATE CHECK:** Only proceed to Part B once A6 passes (or any remaining owner-only physical hardware / elevation step is clearly documented as `PENDING-needs-elevation` / `PENDING-needs-owner-hardware` after verifying on all accessible test media).

---

## Part B: Layout & Messaging Corrections (Simple Mode — Gated Behind A6)
1. **B1 — Stepper Row:** Move `AegisStepper` out of the 56 px top bar into its own 48 px row directly beneath with 1 px divider below and 24 px top margin to page title; collapse step labels below 1000 px width to active label + numbers; keep Professional tab strip in the corresponding 48 px slot; drag region confined to empty top bar space.
2. **B2 — No Default Drive:** Remove any default location selection; primary CTA reads `"Choose where to look"` until selection, then `"Scan <name>"`; sort removable drives before fixed drives; retain capacity bars.
3. **B3 — SSD / TRIM Notice:** Add subtitle copy under page title (`"Aegis looks for deleted files that are still on the drive, and lets you preview them before you recover anything."`); show single neutral `AegisInfoRow` only after selecting SSD with TRIM + `"Why is this?"` collapsible explanation; reuse plain explanation + actions on SSD empty results; update all `simple.*` l10n keys and pass `copy_lint_test.dart`.
4. **B4 — Low Space Placement:** Keep `Low space` chip on drive rows; show low-space notice only on the Recover / destination bar when saving to that drive (no second banner on Choose).
5. Update golden screenshots (`docs/screenshots/`), `layout_overflow_matrix_test.dart`, and fidelity table.

---

## Risks & Mitigations
1. **Administrator Privilege Boundary in Automated Shell:** `CreateFileW` or VHDX attach/format (`diskpart` / `Mount-VHD` / `Format-Volume`) may return `AccessDenied` when the agent runs non-elevated (`IsUserAnAdmin() == 0`). *Mitigation:* Verify what `\\.\E:` allows read-only non-elevated first; implement `scripts/make_windows_fixtures.ps1` + elevation check cleanly so any step requiring admin elevation fails explicitly as `PENDING-needs-elevation` with exact copy-paste owner commands without bypassing OS access controls.
2. **60 GB Live USB Scan Runtime (`\\.\E:`):** Naive full-disk reads or non-indexed `walk()` on a live 60 GB exFAT USB stick can exceed scan timeouts or exhaust memory. *Mitigation:* Stream chunked reads with bounded buffers ($\le$ 1.5 GB ceiling), fix `IOCTL_DISK_GET_LENGTH_INFO` volume sizing, avoid seeking past volume end on VBR handles, and add per-stage progress + hard loop/cycle guards in FAT/exFAT walkers.
3. **False Positives vs Missed OOXML/DOCX Subtypes in Carving:** ZIP-based Office formats (`.docx`, `.xlsx`, `.pptx`) share `PK\x03\x04` headers with `.zip`, and deleting on exFAT clears `InUse` while leaving `NoFatChain` contiguous or cleared FAT entries. *Mitigation:* Validate exFAT `NoFatChain` + Allocation Bitmap free status and ensure `validate_zip` reliably classifies OOXML subtypes (`DOCX`/`XLSX`/`PPTX`) cleanly.
4. **Regression Risk to Existing Simple Mode Widget & Overflow Tests:** Filtering out allocated files by default and moving the Stepper row in Part B will alter Step 1/2/3 assertions and golden baselines. *Mitigation:* Keep Part B strictly isolated after the A6 gate, and update all unit/widget/l10n/golden suites together after each small commit.
