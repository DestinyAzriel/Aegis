# Software Requirements Specification (SRS)
## AegisRecover: Forensic-Grade Data Recovery & Digital Forensics System (v2.1)

**Standard:** Designed to support IEEE 830-1998 / ISO/IEC/IEEE 29148:2018 principles  
**System Version:** 2.1.0  
**Classification:** Enterprise Forensic & Incident Response Grade  

---

### Table of Contents
1. Introduction
2. Overall Description
3. Specific Functional Requirements
   - FR-1: Raw Physical Storage Access & Device Discovery
   - FR-2: Partition & Geometry Parsing Engine (MBR / GPT)
   - FR-3: Deep File Carving & Signature Matching Engine
   - FR-4: AI/ML Fragment Classification & Reassembly Subsystem
   - FR-5: Format-Specific Structural Repairers
   - FR-6: Recycle Bin & Deleted Artifact Recovery
   - FR-7: Session, Case, and Job Orchestration
   - FR-8: Cryptographic Security, Audit & Chain of Custody
   - FR-9: Forensic Reporting & Artifact Export
   - FR-10: Desktop Forensic UI & Telemetry
4. External Interface Requirements (User, Hardware, REST API, WebSocket, Storage)
5. Non-Functional Requirements (Performance, Forensic Integrity, Security, Reliability, Portability)
6. Data Models & Schema Specifications
7. Verification, Validation & Compliance Matrix

---

## 3. Specific Functional Requirements

### 3.1 Module 1: Raw Physical Storage Access & Device Discovery
- **FR-1.1 [Physical Device Enumeration]**: Query all attached storage hardware via WMI and Win32 APIs (`\\.\PhysicalDriveX`).
- **FR-1.2 [Logical Volume Discovery]**: Identify mounted and unmounted logical volumes (`\\.\C:`, etc.), filesystem types, volume GUIDs.
- **FR-1.3 [Forensic Image Ingestion]**: Mount and scan flat raw forensic disk images (`.raw`, `.dd`, `.img`, `.bin`, `.vmdk`).
- **FR-1.4 [Sector-Aligned Direct I/O]**: Read media blocks using unbuffered direct I/O (`FILE_FLAG_NO_BUFFERING`) strictly aligned to physical sector boundaries.
- **FR-1.5 [Bad Sector & Error Handling]**: Handle `ERROR_CRC_ERROR` gracefully without crashing, zero-filling damaged clusters and logging LBA failures.

### 3.2 Module 2: Partition & Geometry Parsing Engine (MBR / GPT)
- **FR-2.1 [MBR Parsing]**: Read sector 0, verify `0x55AA`, decode 4 partition table entries.
- **FR-2.2 [GPT Parsing]**: Parse Protective MBR and Primary GPT Header (`EFI PART`), CRC32 header verification, partition entry array.
- **FR-2.3 [Unallocated Space Detection]**: Compute gaps between partition boundaries and total media geometry.
- **FR-2.4 [Sector Map Generation]**: Generate interactive visual sector layout mapping partition starts and unallocated regions.

### 3.3 Module 3: Deep File Carving & Signature Matching Engine
- **FR-3.1 [Multi-Format Magic Header Detection]**: Match raw byte streams against 40 magic patterns (covering 36 format categories, 21 structured carved signatures, and 8 deep structural repairers) using a compiled multi-pattern regex alternation matcher in a single pass (measured 47.27–95.80 MB/s matcher throughput across noise and sparse media; 67.23 MB/s on mixed realistic media).
- **FR-3.2 [Dual-Strategy Carving & Bifragment Gap Recovery]**: Deep structural format validation and exact length resolution for 21 structured formats (JPEG, PNG, GIF, BMP, PDF, ZIP/OOXML, MP4, RIFF, SQLite, PE, ELF, 7z, EVTX, REGF, etc.). Bifragment gap recovery with decoder-in-the-loop validation.
- **FR-3.3 [LBA Coordinate Tagging]**: Tag every carved artifact with Start/End LBA, byte offset, size, and timestamp.
- **FR-3.4 [Stream Sliding Window & Chunk Overlap]**: Sliding buffer with minimum 16 KB overlap across chunk boundaries to catch split signatures.

### 3.4 Module 4: AI/ML Fragment Classification & Reassembly Subsystem
- **FR-4.1 [Fragment Feature Extraction]**: Compute 89-dimensional statistical feature vector including Shannon entropy, 256-bin byte histogram, and n-gram spectral distribution (<0.5 ms per block).
- **FR-4.2 [ONNX Fragment Classifier]**: Run embedded ONNX model (`fragment_classifier_v1.onnx`) outputting predicted label and confidence.
- **FR-4.3 [Fragment Boundary & Continuation Matching (EXPERIMENTAL)]**: Discontinuous bifragment gap reassembly for JPEG, PNG, and ZIP with decoder-in-the-loop validation. Measured success: 9.70% (16/165) on full arbitrary-gap corpus; 72.50% (29/40) on realistic cluster-aligned fragmentation; 100.00% (165/165) Oracle Upper Bound. Marked strictly as an experimental forensic capability.

### 3.5 Module 5: Format-Specific Structural Repairers
- **FR-5.1 [JPEG Repairer]**: Patch missing Huffman tables, validate SOS/SOF, synthesize missing EOI (`FF D9`).
- **FR-5.2 [PNG Repairer]**: Recalculate chunk CRC32 checksums, append missing `IEND` chunk.
- **FR-5.3 [PDF Repairer]**: Reconstruct damaged xref tables, fix dangling `%%EOF` and trailer dictionaries.
- **FR-5.4 [ZIP / DOCX / XLSX Repairer]**: Re-index local file headers (`PK\x03\x04`), synthesize missing Central Directory End Record.
- **FR-5.5 [SQLite Repairer]**: Validate B-Tree root pages, salvage freelist rows into sanitized SQLite instance.

### 3.6 Module 6: Recycle Bin & Deleted Artifact Recovery
- **FR-6.1 [Windows Recycle Bin Parsing]**: Parse `$I` metadata and `$R` payload pairs from `$Recycle.Bin`.
- **FR-6.2 [Automatic Association]**: Match metadata with payloads to restore original names and paths.

### 3.7 Module 7: Session, Case, and Job Orchestration
- **FR-7.1 [Job State Machine]**: Strict finite state machine transitions: `QUEUED` -> `RUNNING` <-> `PAUSED` -> `COMPLETED`/`FAILED`/`CANCELED` with transition guards, `IllegalStateTransitionError`, and cryptographic audit chaining.
- **FR-7.2 [Asynchronous Background Threading]**: Scans run on background worker threads with cooperative cancellation tokens.
- **FR-7.3 [Checkpoint & Resume Capability]**: Serialize scan state periodically (every 5000 sectors/10s) with atomic `temp + fsync + replace` file writes; verify source media size and header SHA-256 before resuming.

### 3.8 Module 8: Cryptographic Security, Audit & Chain of Custody
- **FR-8.1 [Cryptographic Hash Calculation]**: Concurrent BLAKE3 and SHA-256 calculation for every carved artifact.
- **FR-8.2 [Append-Only Tamper-Evident Audit Log]**: Write all events to hash-chained JSONL log (`audit.log`).
- **FR-8.3 [Digital Signatures for Evidence Manifests]**: Compile and sign JSON session manifests using Ed25519 key pairs.
- **FR-8.4 [AES-256-GCM Artifact Encryption]**: Encrypt extracted artifacts at rest using AES-256-GCM.

### 3.9 Module 9: Forensic Reporting & Artifact Export
- **FR-9.1 [Comprehensive PDF Case Report Generation]**: Render reports using HTML/Jinja2 templates and WeasyPrint/ReportLab.
- **FR-9.2 [Selective & Bulk Artifact Restoration]**: Export artifacts with path sanitization preventing directory traversal.

### 3.10 Module 10: Desktop Forensic UI & Telemetry
- **FR-10.1 [Live Dashboard & Telemetry]**: Real-time WebSocket streaming of MB/s, LBA, percentage, and artifact counts.
- **FR-10.2 [Interactive Hex & Chunk Inspector]**: High-performance hex inspector with color-coded syntax and entropy heatmap.
- **FR-10.3 [Artifact Gallery & Instant Preview]**: Thumbnail/preview rendering for image, text, and PDF artifacts.
- **FR-10.4 [Emergency Lockdown Mode]**: Immediate halt of all disk handles via `/system/lockdown`.

### 3.11 Module 11: Filesystem-Aware Recovery & Indexing (NTFS / FAT / exFAT)
- **FR-11.1 [Universal Filesystem Identification]**: Probe boot sectors and superblocks for NTFS, exFAT, FAT32/16/12, ext4, and APFS with confidence scoring.
- **FR-11.2 [NTFS MFT & Fixup Array Validation]**: Parse NTFS boot parameters (including negative-exponent record sizing) and validate multi-sector Update Sequence tags to detect torn sectors (fault isolation per NFR-4.1).
- **FR-11.3 [NTFS Attribute & Runlist Reconstruction]**: Walk resident and non-resident attributes ($STANDARD_INFORMATION, $FILE_NAME, $DATA, ADS streams) and decode signed relative cluster runlists with cycle detection.
- **FR-11.4 [FAT Family & Long Filename Reassembly]**: Classify FAT12/16/32 variants strictly by cluster count thresholds per the Microsoft specification; reassemble multi-entry LFNs with 8-bit checksum verification; recover deleted `0xE5` entries with `?` character handling.
- **FR-11.5 [exFAT Directory Entry Set Parsing]**: Parse 32-byte directory entry sets (File 0x85, Stream Extension 0xC0 with `NoFatChain` flags, and FileName 0xC1).
- **FR-11.6 [Forensic Recoverability Classification]**: Cross-reference deleted node clusters against volume allocation bitmaps ($Bitmap / FAT table) to classify files as INTACT, PARTIAL (with overwritten fraction), METADATA_ONLY, or LIKELY_ERASED (TRIM detection).
- **FR-11.7 [High-Capacity SQLite WAL Indexing & FTS5 Search]**: Ingest volume hierarchies into a SQLite database with WAL mode, covering indexes on `(parent_id, name)`, and an FTS5 virtual table with insert triggers for fast prefix/substring search across 10M+ nodes.
- **FR-11.8 [USN Journal & Chronological Timeline Generation]**: Extract USN_RECORD_V2 change reasons from `$UsnJrnl:$J` to build a queryable forensic timeline of file creation, deletion, and modification events.
- **FR-11.9 [Filesystem Browsing & Hash-Verified Restore API]**: Provide RESTful endpoints for volume discovery, lazy-paged directory tree browsing, node inspection, and hash-verified file extraction (SHA-256 and BLAKE3).

---

## 4. External Interface Requirements
- **IFR-1 [Flutter Desktop UI]**: Dual-mode Simple & Professional forensic desktop UI sharing `packages/aegis_ui` tokens/components, Riverpod state management, Dark/Light/High-Contrast themes, and responsive telemetry widgets.
- **IFR-2 [Physical Device Handle I/O]**: `CreateFileW` with `GENERIC_READ`, `FILE_FLAG_NO_BUFFERING`.
- **IFR-3 [RESTful API Endpoints]**: Authenticated OpenAPI contract for `/api/health`, `/api/devices`, `/api/jobs`, `/api/artifacts`, `/api/cases`, `/api/recoveries/*`, and `/api/pro/*` with role enforcement.
- **IFR-4 [WebSocket Protocol]**: Real-time bidirectional streaming on `/ws/{client_id}` and `/ws/jobs/{job_id}`.
- **IFR-5 [Storage Interfaces]**: SQLite local database and optional MinIO S3 object storage.

---

## 5. Non-Functional Requirements
- **NFR-1.1 [Carve Throughput]**: Full forensic carving pipeline designed to sustain $\ge 50$ MB/s on realistic mixed data via multiprocessing worker pool (empirically measured at 82.24 MB/s with 4 workers on 1 GB realistic mix, and up to 299.66 MB/s on sparse media; single-process baseline 23.38 MB/s). Signature matcher scanning achieves 47.27–95.80 MB/s.
- **NFR-1.2 [Memory Ceiling]**: Peak working set $\le$ 1.5 GB RAM.
- **NFR-1.3 [WebSocket Latency]**: Stream updates at 200–500 ms intervals.
- **NFR-2.1 [Zero Write Safety]**: Choke-point enforcement preventing any write handle to source media.
- **NFR-2.2 [Cryptographic Immutability]**: Tamper-evident hash chaining in audit logs.
- **NFR-3.1 [Privilege Enforcement]**: HTTP 403 on privileged operations if process is not elevated.
- **NFR-3.2 [Safe Path Normalization]**: Path traversal protection on all input/output paths.
- **NFR-4.1 [Fault Isolation]**: Parser/repairer failures mark artifact CORRUPTED without terminating scan.
- **NFR-4.2 [Graceful Shutdown]**: Clean handle release and log flush within 3 seconds of termination.
- **NFR-5.1 [Portability]**: Windows 10/11 x64 and Linux support.

