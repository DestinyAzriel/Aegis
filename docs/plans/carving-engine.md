# Architectural Plan: High-Precision, High-Throughput Carving Engine & Resumable Job FSM

## 1. Executive Summary & Product Vision
This plan establishes the architecture for rebuilding the file carving subsystem of AegisRecover into a high-precision, high-throughput, format-aware, and resumable engine located in `src/core/carving/`. It resolves the 46.2% precision bottleneck (identified in the forensic audit) and bridges carving directly with the filesystem layer (`src/core/filesystems/`) to avoid redundant scanning of allocated cluster space.

In strict adherence to `AGENTS.md`:
1. **Source Media is Sacred:** All reads route strictly through `src/core/media/` (`ReadOnlyMedia.read_at()`). Zero write handles to source media.
2. **Every Claim Verifiable:** Precision, recall, and throughput numbers are measured directly from reproducible test fixtures; no benchmarks or compliance claims are fabricated.
3. **Determinism:** Identical input + configuration = identical carved artifacts, hashes, and offsets.
4. **Fault Isolation:** Corrupted files or parser faults isolate the artifact with `structure_complete=False` and continue the scan loop (NFR-4.1).
5. **Memory Ceiling ($\le 1.5$ GB):** Streaming chunk iterators with bounded memory buffers and worker queues.

---

## 2. Architecture & Module Layout

```
src/core/carving/
├── __init__.py               # Public exports (CarvingEngine, SignatureRegistry, CarvedArtifact)
├── signatures.py             # Declarative signature registry dataclasses, confidence tiers, categories
├── matcher.py                # Fast multi-pattern search (vectorized regex / Aho-Corasick)
├── engine.py                 # Core carving engine coordinating matcher, validators, and filesystem map
├── parallel.py              # Multiprocessing / thread worker pool with ordered result merging
├── bifragment.py             # Bifragment gap carving for JPEG, PNG, ZIP (decoder-in-the-loop)
├── deduplication.py          # Hash-based linking between carved artifacts and filesystem nodes
├── unallocated_map.py        # Translates filesystem allocated runs into unallocated/unaccounted scan ranges
└── formats/                  # Dedicated structural validators and length resolvers
    ├── __init__.py           # Format registry and factory
    ├── jpeg.py               # Marker walk, SOF/SOS presence, EXIF sanity, EOI terminator
    ├── png.py                # Chunk sequence (IHDR, IDAT, IEND), chunk CRC32 verification
    ├── gif.py                # Block walk, screen descriptor sanity, trailer 0x3B
    ├── bmp.py                # DIB header verification, biSizeImage vs file size
    ├── pdf.py                # %%EOF search, cross-reference (xref/startxref) resolution
    ├── zip_ooxml.py          # Local headers, Central Directory, EOCD, docx/xlsx/pptx detection
    ├── media_container.py    # MP4/MOV atom walk, RIFF (AVI/WAV/WEBP) chunk sizing
    ├── database.py           # SQLite header validation, page size, total pages
    ├── executable.py         # PE (DOS/PE headers, section tables), ELF header sanity
    ├── compound.py           # OLE2 (Compound File Binary Format / CFB) header and FAT sanity
    ├── archive.py            # 7z, RAR (v4/v5), GZ, BZ2 headers and length resolvers
    ├── audio.py              # MP3 sync frame walk and consecutive frame bitrate verification
    └── system_logs.py        # Windows EVTX and Registry REGF header checksum verification
```

---

## 3. Detailed Technical Design by Component

### 3.1 Filesystem-Aware Scan Integration (`unallocated_map.py`)
- **Modes:**
  - `FS_AWARE` (Default): Queries the session's `FileSystem` / `FileSystemIndex` for all allocated `DataRun` spans. Inverts allocated spans into an ordered list of unaccounted byte ranges. Scans only these ranges.
  - `UNALLOCATED_ONLY`: Scans strictly sectors identified as free in the volume allocation bitmap ($Bitmap / FAT).
  - `FULL_DISK`: Ignores filesystem metadata; scans the entire LBA range `0..size`. Automatically chosen when filesystem probing returns confidence 0.0.
- **Deduplication (`deduplication.py`):**
  - Carved files calculate SHA-256 and BLAKE3 upon validation.
  - If a hit matches a known `FsNode.sha256` from the filesystem index:
    - Sets `linked_node_id = node.node_id`.
    - Hidden from the default "New Finds" UI view while preserved in the forensic evidence manifest.

### 3.2 High-Throughput Declarative Signature Engine (`signatures.py`, `matcher.py`)
- **Declarative Spec:**
  ```python
  @dataclass(frozen=True)
  class FileSignature:
      name: str
      extension: str
      mime: str
      category: str
      magic: bytes
      magic_offset: int = 0
      min_header_len: int = 16
      max_size: int = 100 * 1024 * 1024
      footer: Optional[bytes] = None
      base_confidence: float = 0.8
      ambiguous: bool = False
  ```
- **Ambiguous Header Tightening:** Formats with short headers (ICO `\x00\x00\x01\x00`, TTF `\x00\x01\x00\x00`, BMP `BM`, MZ `MZ`) are flagged `ambiguous=True`, assigned lower base confidence (0.4), and routed through strict structural validators before emitting an artifact.
- **Matcher Pipeline:**
  - Single compiled bytes regex alternation combining all non-ambiguous and ambiguous signatures.
  - Multi-pattern search runs over aligned 1 MB to 4 MB buffers from `ReadOnlyMedia.iter_chunks()`.
  - Targeted single-core throughput: $\ge 100$ MB/s.

### 3.3 Structural Format Validation & Exact Length Resolution
Each format in `formats/` implements:
- `resolve_length(media, offset, max_len) -> Optional[int]`: Returns exact byte length without reading past EOF.
- `validate_structure(data: bytes) -> ValidationResult`: Returns `(score: float, complete: bool, truncated: bool, reason: str)`.

Formats implemented:
1. **JPEG**: Validates SOI (`0xFFD8`), walks variable-length markers (`0xFFE0`..`0xFFFE`), confirms SOF and SOS, verifies EOI (`0xFFD9`).
2. **PNG**: Checks 8-byte signature, walks chunks (`IHDR`, `PLTE`, `IDAT`, `IEND`), recalculates CRC-32 on each chunk header+data.
3. **GIF**: Checks `GIF87a`/`GIF89a`, screen descriptor dimensions, sub-blocks, trailer `0x3B`.
4. **BMP**: Checks `BM`, verifies `bfSize`, `biSize`, image data offset, dimensions sanity.
5. **PDF**: Locates `%PDF-`, searches backward for `%%EOF`, parses `startxref` pointer.
6. **ZIP / OOXML**: Parses local file headers (`PK\x03\x04`), finds EOCD (`PK\x05\x06`), validates central directory count, identifies DOCX/XLSX/PPTX via internal filenames (`[Content_Types].xml`).
7. **MP4 / MOV**: Atom parser validating `ftyp`, `moov`, `mdat` sizes up to file boundary.
8. **RIFF (AVI / WAV / WEBP)**: Reads 4-byte little-endian chunk size at offset 4; verifies Form Type (`AVI `, `WAVE`, `WEBP`).
9. **SQLite**: Validates header string, page size power-of-2 ($512..65536$), page count vs file size.
10. **PE / ELF**: PE validates `MZ`, `e_lfanew` pointer, `PE\x00\x00` signature, section headers. ELF validates `\x7fELF`, 32/64-bit class, endianness, section header table.
11. **OLE2 (Compound Document)**: Validates `\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1`, sector size ($2^9$ or $2^{12}$), FAT chain sector count.
12. **7z / RAR / GZ / BZ2**: Exact header verification, compression flags, length calculation.
13. **MP3**: Walks consecutive sync frames (`0xFFE` / `0xFFF`) verifying sample rate and bitrate consistency across 3+ frames to eliminate false hits.
14. **EVTX / REGF**: Windows Event Log header (`ElfFile\x00`), Registry hive header (`regf`), header checksum calculation.

### 3.4 Bifragment Gap Carving (`bifragment.py`)
- Scoped to JPEG, PNG, and ZIP.
- Triggered when Fragment 1 is valid but truncated before trailer/EOCD.
- Searches candidate secondary chunks within configurable window (default 2 MB) based on:
  - Byte transition entropy / histogram matching.
  - In-the-loop decoding: Pillow `Image.open()` verification for JPEG/PNG, `zipfile.ZipFile.testzip()` for ZIP.
- Emits artifact with multi-run `DataRun` list and `reassembled=True`.

### 3.5 Job State Machine & Resumable Checkpoints (`src/core/session.py`)
- **State Machine:**
  ```
  QUEUED ──> RUNNING <───> PAUSED
                │
                ├──> COMPLETED
                ├──> FAILED
                └──> CANCELED
  ```
- Any unauthorized state jump raises `IllegalStateTransitionError`.
- **Cooperative Pause:** Sets event flag; scanner finishes current chunk, commits checkpoint, enters wait state.
- **Checkpoints:**
  - Written every 10 seconds or 5,000 sectors.
  - Atomic write: write to `.checkpoint.tmp` $\to$ `fsync()` $\to$ `os.replace()`.
  - Contents: `session_id`, `job_id`, `state`, `current_lba`, `end_lba`, `scan_mode`, `artifacts_found`, `last_artifact_id`, `read_error_map_summary`, `signature_set_hash`.
  - Startup recovery: scans for uncompleted jobs; resumes from `current_lba` without duplicate artifacts.

---

## 4. Execution Sequence & Commit Milestones

1. **Phase 0: Carry-Over & Ground-Truth Infrastructure**
   - Implement `unallocated_map.py` and `deduplication.py`.
   - Update `/fs/restore` to preserve original timestamps via `os.utime()`.
   - Create `docs/TEST_CORPUS.md` documenting acquisition of external forensic images.
   - Run 1,000,000 synthetic MFT and 5,000,000 node indexing benchmark; optimize SQLite WAL settings if needed.

2. **Phase 1: Profiling Baseline**
   - Run cProfile / py-spy on a 1 GB synthetic disk scan.
   - Record exact profile hotspots in `docs/BENCHMARKS.md`.

3. **Phase 2: Carving Engine Package (`src/core/carving/`)**
   - Implement `signatures.py` with full declarative registry.
   - Implement `matcher.py` with vectorized/compiled regex pattern matcher.
   - Test single-core and parallel worker pool throughput against 1 GB image.

4. **Phase 3: Structural Validators & Length Resolvers**
   - Implement all 14 format validators with unit tests.
   - Generate `tests/fixtures/make_carve_images.py` with noise, back-to-back files, nested thumbnails, decoys, and truncated streams.
   - Measure precision & recall (target $\ge 95\%$). Record baseline JSON.

5. **Phase 4: Bifragment Gap Carving**
   - Implement `bifragment.py` for JPEG, PNG, ZIP.
   - Add unit tests with fragmented synthetic images.

6. **Phase 5: Job State Machine & Checkpoints**
   - Implement FSM in `src/core/session.py`.
   - Add `/api/jobs/{id}/pause` and `/api/jobs/{id}/resume`.
   - Add checkpoint persistence and mid-run crash-recovery test.

7. **Phase 6: Full Regression, Docs & Verification**
   - Verify AST guard `test_no_direct_media_open.py`.
   - Run full test suite.
   - Write `docs/CARVING.md`, `docs/CARVING_COVERAGE.md`, update `TRUTH_MATRIX.md`, `SRS.md`, `CHANGELOG.md`, `ISSUES.md`.

