# AegisRecover Filesystem-Aware Recovery Architecture

This document describes the design, data model, drivers, and API of the `src/core/filesystems/` package in AegisRecover.

---

## 1. Architectural Overview

The filesystem layer bridges low-level, sector-aligned raw media access (`ReadOnlyMedia`) with high-level file metadata, hierarchy reconstruction, deleted entry recovery, and forensic timeline generation.

```
                  ┌────────────────────────────────────────┐
                  │    User Interface (Simple / Expert)    │
                  └───────────────────┬────────────────────┘
                                      │ REST API / WebSocket
                  ┌───────────────────▼────────────────────┐
                  │          src/service/server.py         │
                  │   /fs/volumes, /fs/children, /fs/node  │
                  └───────────────────┬────────────────────┘
                                      │
                  ┌───────────────────▼────────────────────┐
                  │   src/core/filesystems/service.py      │
                  │       FileSystemRecoveryService        │
                  └─────────┬────────────────────┬─────────┘
                            │                    │
              ┌─────────────▼──────┐      ┌──────▼─────────────┐
              │  NtfsFileSystem    │      │   FatFileSystem    │
              │  - $Boot, $MFT     │      │   - BPB, FAT Table │
              │  - Fixup checks    │      │   - LFN reassembly │
              │  - Runlists, USN   │      │   - 0xE5 recovery  │
              └─────────────┬──────┘      └──────┬─────────────┘
                            │                    │
              ┌─────────────▼────────────────────▼─────────────┐
              │           src/core/filesystems/index.py        │
              │         FileSystemIndex (SQLite WAL + FTS5)    │
              └─────────────────────┬──────────────────────────┘
                                    │
              ┌─────────────────────▼──────────────────────────┐
              │           src/core/media/ (ReadOnlyMedia)      │
              │    Single Choke Point — Strictly Read-Only     │
              └────────────────────────────────────────────────┘
```

---

## 2. Universal Filesystem Data Model (`model.py`)

Every filesystem driver emits nodes using the unified `FsNode` model:

- `node_id`: Stable identifier (e.g. `ntfs:rec12`, `fat:/docs/file.txt:1048576`).
- `parent_id`: Identifier of parent directory node (enables hierarchical tree navigation).
- `name`: Clean filename (Win32 preferred for NTFS, LFN reassembled for FAT).
- `full_path`: Reconstructed absolute volume path (or `$Orphan/...` for isolated orphans).
- `kind`: `FILE`, `DIRECTORY`, `SYMLINK`, `STREAM_ADS`, `SPECIAL`.
- `state`: `ALLOCATED`, `DELETED`, `ORPHAN`, `CORRUPTED`.
- `size_bytes`: Real byte length.
- `timestamps`: Forensic timestamps (UTC ISO 8601) with attribute provenance ($SI vs $FN, FAT 2s).
- `data_runs`: List of `DataRun(start_byte, length_bytes, is_sparse)`.
- `resident_data`: Byte buffer if content is stored directly within directory entry or MFT record.
- `recoverability`: `INTACT`, `PARTIAL`, `METADATA_ONLY`, `LIKELY_ERASED`.
- `notes`: Plain English reasons for user presentation (Simple Mode compliant).

---

## 3. Filesystem Drivers

### 3.1 NTFS (`src/core/filesystems/ntfs/`)
- **Boot Sector (`boot.py`)**: Validates `NTFS` OEM ID, calculates cluster size, parses negative-exponent record sizing ($2^{|\text{value}|}$ bytes for values $< 0$), locates primary and mirrored `$MFT`.
- **MFT Parsing & Fixup Array (`mft.py`)**: Validates multi-sector Update Sequence tags. Rejects torn writes; isolates damaged records as `CORRUPTED` per NFR-4.1.
- **Attributes (`attributes.py`)**: Walks resident/non-resident attributes with bounds checks: `$STANDARD_INFORMATION` (0x10), `$FILE_NAME` (0x30 with namespace priority: Win32 > DOS), `$DATA` (0x80) including Alternate Data Streams (ADS).
- **Runlist Decoding (`runlist.py`)**: Decodes signed relative cluster offsets, sparse runs, detects runlist cycles, and validates offsets against volume boundaries.
- **USN Journal (`usn.py`)**: Parses USN_RECORD_V2 structures from `$UsnJrnl:$J` to construct chronological file event timelines (`TimelineEvent`).
- **Driver (`parser.py`)**: 2-pass streaming walk with path reconstruction and orphan isolation under `$Orphan/`.

### 3.2 FAT Family & exFAT (`src/core/filesystems/fat/`)
- **BPB Parser (`bpb.py`)**: Decodes BIOS Parameter Block; classifies FAT variant (FAT12 / FAT16 / FAT32) strictly by data cluster count thresholds per the Microsoft FAT specification, not by label string. Handles exFAT 64-bit parameters.
- **FAT Table (`fat_table.py`)**: Reads 12-, 16-, and 32-bit cluster pointers with cycle detection (visited set) and End-of-Chain markers.
- **Directory Parser (`directory.py`)**: Reassembles Long File Names (LFN) across reverse entry chains with 8-bit checksum verification. Recovers deleted entries (`0xE5`), marking missing first characters with `?` while preserving names recovered from intact LFN headers.
- **exFAT Engine (`exfat.py`)**: Parses 32-byte directory entry sets (0x85 File Directory, 0xC0 Stream Extension with `NoFatChain` flag, 0xC1 File Name).
- **Driver (`parser.py`)**: Directory walk with depth bounding and contiguous run assumption for deleted files.

---

## 4. Recoverability Classifier (`recoverability.py`)

Deleted and orphan files are cross-checked against the volume's cluster allocation bitmap (`$Bitmap` or FAT table):
- **INTACT**: All referenced clusters remain free / unallocated.
- **PARTIAL**: A fraction of clusters have been reallocated to newer files; calculates overwritten percentage and explains in plain English.
- **METADATA_ONLY**: All clusters have been reallocated, or directory entry records zero data length.
- **LIKELY_ERASED**: All data regions appear sparse or zeroed, indicating potential SSD TRIM execution.

---

## 5. Persistent Index Store (`index.py`)

Nodes are ingested into a SQLite database with:
- **Write-Ahead Logging (WAL)**: `PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL;` for high-throughput concurrent reads.
- **Covering Indexes**: `idx_nodes_parent_name` on `(parent_id, name)` for fast lazy-loaded tree rendering.
- **Full-Text Search (FTS5)**: Virtual table `nodes_fts` with automated SQLite insert triggers for substring and wildcard file search.
- **Timeline Table**: Chronological indexing of all forensic events.

---

## 6. REST API Endpoints

All endpoints are protected under the existing Bearer authentication middleware:

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/api/sessions/{id}/fs/volumes` | `GET` | List all detected filesystems and partitions for session media. |
| `/api/sessions/{id}/fs/children` | `GET` | Paginated listing of child nodes under `node` (or root). Supports `state`, `limit`, `cursor`, and search `q`. |
| `/api/sessions/{id}/fs/node/{node_id}` | `GET` | Retrieve full forensic metadata for a specific node. |
| `/api/sessions/{id}/fs/timeline` | `GET` | Query chronological filesystem events filtered by date range and event type. |
| `/api/sessions/{id}/fs/restore` | `POST` | Safely stream and restore a node to a destination directory with SHA-256 and BLAKE3 verification. |

