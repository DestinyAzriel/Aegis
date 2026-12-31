# AegisRecover Forensic Structural Repair Architecture

## 1. Product Vision & Principles
AegisRecover implements structural repair for damaged, truncated, or container-corrupted artifacts recovered during forensic scans.
- **SOURCE MEDIA IS SACRED**: No repairer ever writes to, modifies, or deletes raw disk sectors or source images.
- **ISOLATED OUTPUT**: All repairs output into an isolated, safe target path (`.tmp/repairs/` or user destination).
- **INDEPENDENT VERIFICATION**: The status `REPAIRED_VERIFIED` is granted **only** when an external reference library (Pillow, pypdf, zipfile, sqlite3) fully loads the output with zero errors.
- **FAULT ISOLATION**: If a repairer encounters an unhandled exception, it logs the technical details, marks the outcome `FAILED`, and never crashes or stops a background scan.
- **PROGRESSIVE DISCLOSURE**: Simple Mode displays plain-language descriptions; Expert Mode provides byte offsets, action logs, and decoder diagnostics.

## 2. Core Abstractions (`src/core/repair/base.py`)
- `Issue(code, offset, severity, plain_message, expert_detail)`
- `Diagnosis(issues, is_healthy, summary)`
- `RepairAction(description, offset, bytes_modified)`
- `RepairStatus`: `NOT_NEEDED`, `REPAIRED_VERIFIED`, `REPAIRED_PARTIAL`, `FAILED`
- `RepairResult`: status, actions, verification_method, verification_passed, verification_detail, output_sha256, output_blake3, confidence, recovered_fraction, user_message, expert_details
- `BaseRepairer`: abstract contract with `diagnose()` and `repair()`

## 3. The Five Format Repairers
1. **JPEG (`JpegRepairer`)**: ITU-T T.81 marker walk, repairs missing EOI, injects standard Annex K DHT tables, resyncs corrupt marker lengths, and falls back to partial scanline rendering with neutral grey fill (`REPAIRED_PARTIAL`).
2. **PNG (`PngRepairer`)**: Chunk walk, recalculates IHDR/IDAT CRCs, strips corrupt trailing chunks, recovers truncated IDAT via streaming deflate, synthesizes missing IEND chunks.
3. **ZIP / OOXML (`ZipRepairer`)**: Scans Local File Headers (LFH), verifies CRC32 and decompression of entries, rebuilds central directory and EOCD, validates OOXML `[Content_Types].xml` and XML well-formedness.
4. **PDF (`PdfRepairer`)**: Scans object markers (`n g obj`), locates `/Catalog` and `/Pages`, synthesizes xref table, trailer, `startxref`, and `%%EOF`. Verified with `pypdf.PdfReader`.
5. **SQLite (`SqliteRepairer`)**: Corrects corrupted header fields (page size, page count, reserved bytes), pads truncated pages to multiples of page size, and salvages valid records into a fresh clean database. Verified via `sqlite3 PRAGMA integrity_check`.

## 4. REST API Integration (`src/service/server.py`)
- `POST /api/artifacts/{id}/repair`: Triggers structural repair on candidate artifact, creates child artifact in session DB, and logs tamper-evident audit record.
- `GET /api/artifacts/{id}/repairs`: Retrieves historical repair attempts and action audit logs for an artifact.

