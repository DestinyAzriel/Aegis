# Architectural Plan: Modular Filesystem-Aware Recovery

## 1. Goal & Product Vision
Extract all filesystem parsing and recovery logic out of `src/service/server.py` into a robust, high-performance, modular package `src/core/filesystems/` built strictly upon the read-only sector-aligned media access layer (`src/core/media/`).

Enforce the core product non-negotiables:
1. **Source Media is Sacred:** Zero write paths to source devices/images. All access via `open_media()` and `ReadOnlyMedia.read_at()`.
2. **Deterministic & Fault-Isolated:** Damaged records yield `CORRUPTED` nodes with diagnostic notes without halting the scan (NFR-4.1).
3. **Strict Memory Ceiling ($\le 1.5$ GB):** Streamed MFT parsing and SQLite WAL-backed indexing; no unbounded in-memory tree nodes.
4. **Honesty to Users:** Plain-language recoverability classification (`INTACT`, `PARTIAL`, `METADATA_ONLY`, `LIKELY_ERASED`) and SSD TRIM awareness.

---

## 2. Package Architecture & Layout

```
src/core/filesystems/
├── __init__.py           # Public exports (FileSystem, FsNode, Recoverability, etc.)
├── model.py              # Unified VirtualFileSystem data model (FsNode, Run, Timestamps)
├── base.py               # Abstract FileSystem ABC (probe, mount, walk, open_data)
├── detect.py             # Heuristic and signature filesystem detection per partition or raw offset 0
├── index.py              # Persistent SQLite WAL + FTS5 index store with streaming batched inserts
├── ntfs/
│   ├── __init__.py
│   ├── boot.py           # $Boot BPB parsing, cluster size, $MFT/$MFTMirr cluster locations
│   ├── mft.py            # Record parsing, fixup validation (torn record detection), slack space
│   ├── attributes.py     # $SI, $FN, $DATA (resident/non-resident), $INDEX_ROOT, $INDEX_ALLOCATION
│   ├── runlist.py        # Signed offset runlist decoder with cycle and boundary protection
│   ├── usn.py            # $UsnJrnl:$J and $LogFile event extraction for forensic timeline
│   └── parser.py         # NTFS filesystem implementation (walk, path resolution, orphan tree)
├── fat/
│   ├── __init__.py
│   ├── bpb.py            # BPB parser, cluster count calculation for FAT12/16/32/exFAT
│   ├── fat_table.py      # FAT table reader with loop detection & cluster chain resolution
│   ├── directory.py      # LFN reassembly, 0xE5 deleted entry recovery, '?' initial character recovery
│   ├── exfat.py          # exFAT boot region, allocation bitmap, entry sets, NoFatChain support
│   └── parser.py         # FAT/exFAT filesystem implementation
├── ext4/                 # Registered stub raising NotSupportedYet
│   └── __init__.py
├── apfs/                 # Registered stub raising NotSupportedYet
│   └── __init__.py
└── service.py            # FileSystemRecoveryService orchestrator (partition -> detect -> mount -> index -> carve)
```

---

## 3. Data Model (`model.py`)

- **`FsNode`**:
  - `node_id: str` (e.g. `ntfs:vol0:rec12345` or `fat:vol0:off1048576`)
  - `parent_id: Optional[str]`
  - `name: str`
  - `full_path: str`
  - `kind: NodeKind` (`FILE`, `DIRECTORY`, `SYMLINK`, `STREAM_ADS`, `SPECIAL`)
  - `state: NodeState` (`ALLOCATED`, `DELETED`, `ORPHAN`, `CORRUPTED`)
  - `size_bytes: int`
  - `timestamps: FsTimestamps` (Created, Modified, Accessed, MFT-Changed in UTC; notes provenance: `$SI` vs `$FN` or FAT 2s resolution)
  - `data_runs: List[DataRun]` (`[(byte_offset, length_bytes, is_sparse)]`)
  - `resident_data: Optional[bytes]`
  - `attributes: Dict[str, Any]` (readonly, hidden, system, encrypted, compressed)
  - `fs_type: str` (`NTFS`, `FAT32`, `exFAT`, etc.)
  - `source_record_id: int` (MFT record number or directory entry byte offset)
  - `recoverability: Recoverability` (`INTACT`, `PARTIAL`, `METADATA_ONLY`, `LIKELY_ERASED`)
  - `notes: List[str]` (Diagnostic forensic reasons, e.g., "Clusters assumed contiguous", "Parent MFT record reused", "SSD TRIM detected")

---

## 4. Migration & Implementation Sequence

1. **Step 0 (Carry-Over Partition Hardening):**
   - Add extended partition / EBR chain walking with loop protection to `src/core/partition.py`.
   - Add overlapping partition detection and flagging.
   - Add hybrid MBR/GPT handling.
   - Add truncated image and zero-length entry guards.
   - Add exact unallocated range calculation with off-by-one verification.
   - Expand `tests/fixtures/make_images.py` and `tests/unit/test_partition.py`.
   - Ensure 100% pass before proceeding.

2. **Step 1 (Core Filesystem Skeleton):**
   - Implement `model.py`, `base.py`, `detect.py`, `index.py`.
   - Implement SQLite FTS5 store with covering indexes and pagination.

3. **Step 2 (NTFS Engine):**
   - Extract and modularize NTFS parsing logic from `server.py`.
   - Implement update sequence fixup validation, $MFTMirr fallback, runlist decoder with boundary checks, orphan handling, $UsnJrnl timeline events, and $Bitmap parsing.

4. **Step 3 (FAT12/16/32 & exFAT Engine):**
   - Extract and modularize FAT directory parsing from `server.py`.
   - Implement LFN reassembly with checksum verification, 0xE5 entry recovery, FAT loop detection, and exFAT entry set parser.

5. **Step 4 (Pipeline & Server Integration):**
   - Implement `FileSystemRecoveryService` orchestrating volume mounting, walking, streaming extraction, and unallocated cluster mapping for carver coordination.
   - Expose REST endpoints in `server.py` behind Bearer auth.
   - Remove duplicate legacy implementations in `server.py`, shrinking the monolith.

6. **Step 5 (Recoverability & SSD TRIM Engine):**
   - Cross-check data runs against cluster allocation bitmaps to calculate overwritten fractions and assign `INTACT` / `PARTIAL` / `METADATA_ONLY` / `LIKELY_ERASED`.

7. **Step 6 & 7 (Test Corpus, Benchmarks & Documentation):**
   - Pure-Python deterministic synthetic filesystem generator (`tests/fixtures/make_fs_images.py`).
   - Comprehensive unit, ground-truth precision/recall, and Hypothesis fuzz tests.
   - Benchmark 1M-record synthetic MFT parsing.
   - Update `docs/FILESYSTEMS.md`, `docs/TRUTH_MATRIX.md`, `docs/SRS.md`, `CHANGELOG.md`.

---

## 5. Forensic Risks & Mitigations

- **Risk: Cyclic EBR or corrupted MFT runlist causing infinite loops.**
  - *Mitigation:* Bounded iteration count and set of visited LBAs/clusters. Cycle detection breaks immediately and flags `CORRUPTED`.
- **Risk: Out-of-bounds runlists reading beyond disk capacity.**
  - *Mitigation:* Strict validation against partition size before scheduling reads.
- **Risk: Memory exhaustion during 10M-node MFT scan.**
  - *Mitigation:* SQLite batching (insert every 5,000 records) and streaming generator pipeline; no whole-tree memory allocation.

