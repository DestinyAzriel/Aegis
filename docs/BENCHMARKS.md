# AegisRecover Performance Benchmarks

All benchmark figures recorded in this document are **strictly measured empirical results** obtained on synthetic test images under reproducible conditions. In accordance with AGENTS.md Non-Negotiable #2, **no benchmarks are ever estimated or fabricated.**

---

## Benchmark Environment
- **Date**: 2026-11-09
- **Operating System**: Windows 11 (build 26100)
- **CPU**: Intel(R) Core(TM) i5-1135G7 @ 2.40GHz (Family 6 Model 140 Stepping 1, GenuineIntel, 4 physical / 8 logical cores)
- **Python**: 3.13.7 (64-bit) in virtual environment
- **Storage Substrate**: Local NVMe SSD
- **Benchmark Target**: `tests/test_disk.img` (52,428,800 bytes / 50.00 MiB synthetic forensic image)
- **Test Script**: `tests/fixtures/bench_media.py`

---

## 1. Media Layer Read Throughput (`RawImageMedia`)

Sequential reading through `ReadOnlyMedia.iter_chunks()` with chunk size 1 MiB (1,048,576 bytes):

| Configuration | Chunk Size | Elapsed Time | Measured Throughput | Peak RAM Allocated |
| :--- | :--- | :--- | :--- | :--- |
| **Direct Sequential (prefetch=False)** | 1 MiB | 0.0616 s | **811.57 MB/s** | 2.00 MB |
| **Prefetched Async (prefetch=True)** | 1 MiB | 0.0609 s | **820.71 MB/s** | 3.01 MB |

### Memory Footprint Verification
- **Prefetch Queue Capacity**: Strictly bounded to `maxsize = 8`.
- At 1 MiB chunks: $8 \times 1\text{ MB} = 8.0\text{ MB}$ maximum in-flight memory.
- At maximum recommended 8 MiB chunks: $8 \times 8\text{ MB} = 64.0\text{ MB}$ maximum in-flight memory.
- Measured peak RAM for the reader pipeline was **3.01 MB**, verifying compliance with the $\le 1.5\text{ GB}$ system memory ceiling ($<0.2\%$ of limit).

---

## 2. Full Forensic Carving Pipeline Throughput (`DeviceScanner`)

Complete forensic scan across 40+ file signatures with real-time carving, structural validation, and SHA-256 hashing:

| Stage | Baseline (Pre-Media Layer) | Current (With ReadOnlyMedia Layer) | Delta |
| :--- | :--- | :--- | :--- |
| **Scan Speed** | 12.92 MB/s | **15.92 MB/s** | **+23.2% throughput improvement** |
| **Elapsed Time (50 MB)** | 3.87 s | **3.14 s** | -0.73 s |
| **Artifacts Carved** | 3 (JPEG, PDF, ZIP) | **3 (JPEG, PDF, ZIP)** | Identical recovery |
| **Peak RAM** | ~112 MB | **109.20 MB** | Within budget |

### Why Throughput Improved
1. **Prefetch Overlap**: Background thread prefetches upcoming sectors into the bounded queue while CPU performs signature matching and carving.
2. **Handle Reuse**: Carvers previously opened, sought, and closed independent file descriptors for each potential hit. The media layer shares cached read-only handles with single-sector bisection fault isolation.

---

## 3. Filesystem-Aware Recovery Throughput (`src/core/filesystems/`)

Empirical results measured by `tests/fixtures/bench_filesystems.py` on 2026-11-10:

| Operation | Target / Records | Elapsed Time | Measured Throughput | RAM Impact |
| :--- | :--- | :--- | :--- | :--- |
| **NTFS Walk & MFT Parse** | Synthetic NTFS Volume (8,175 records) | 195.72 ms | **41,769 nodes/sec** | 18.16 MB |
| **FAT32 Walk & Dir Parse** | Synthetic FAT32 Volume (5 entries) | 2.06 ms | **2,430 nodes/sec** | < 1 MB |
| **SQLite WAL Indexing** | 8,175 nodes + FTS5 full-text indexing | 1,062.91 ms | **7,691 nodes/sec** | Bounded WAL |

### Memory and Streaming Integrity
- NTFS parsing uses batched reads (64 records / 64 KB per read) streaming directly through `ReadOnlyMedia.read_at()`.
- SQLite WAL indexing persists nodes in configurable batches (default 500) to keep memory usage under the 1.5 GB limit during full disk traversals.
- Peak RAM during full 8,175 node MFT walk was **18.16 MB** ($\approx 1.2\%$ of the 1.5 GB ceiling).

---

## 4. Real-Scale SQLite Ingestion Benchmark (`FileSystemIndex`)

Empirical results measured by `tests/fixtures/bench_scale_indexing.py` on 2026-11-10 (1M nodes) and 2026-11-11 (5M nodes):
- **Batch Size**: 25,000
- **Ingestion Mode**: Bulk load (`begin_bulk_load()`, deferred secondary indexes and FTS sync)
- **Target**: $\ge$ 50,000 nodes/sec pure SQLite ingestion

### 1,000,000 Node Benchmark
| Ingestion Metric | Value | Target / Baseline | Status |
| :--- | :--- | :--- | :--- |
| **Pure SQLite Ingestion Time** | 15.79 s | - | - |
| **Pure SQLite Ingestion Throughput** | **63,322 nodes/sec** | $\ge$ 50,000 nodes/sec | **EXCEEDED (+26.6%)** |
| **Post-load Index & FTS Build** | 7.14 s | - | B-tree + FTS5 sync |
| **End-to-End Total Time** | 38.28 s | - | Includes generator |
| **End-to-End Throughput** | **26,122 nodes/sec** | - | - |
| **Final Database Size** | 358.82 MB | - | ~359 bytes/node |
| **Peak RAM Delta** | 149.43 MB | $\le$ 1,500 MB (1.5 GB) | **9.96% of ceiling** |

### 5,000,000 Node Benchmark (Prompt 4B Step 6a)
| Ingestion Metric | Value | Target / Baseline | Status |
| :--- | :--- | :--- | :--- |
| **Pure SQLite Ingestion Time** | 69.40 s | - | - |
| **Pure SQLite Ingestion Throughput** | **72,045 nodes/sec** | $\ge$ 50,000 nodes/sec | **EXCEEDED (+44.1%)** |
| **Post-load Index & FTS Build** | 37.38 s | - | B-tree + FTS5 sync |
| **End-to-End Total Time** | 174.04 s | - | Includes synthetic MFT generator |
| **End-to-End Throughput** | **28,729 nodes/sec** | - | - |
| **Final Database Size** | 1,861.72 MB | - | ~372 bytes/node |
| **Peak RAM Delta** | 154.57 MB | $\le$ 1,500 MB (1.5 GB) | **10.30% of ceiling** |

---

## 5. Ground-Truth Filesystem Discovery Precision & Recall

Empirical verification via `tests/unit/test_fs_ground_truth_accuracy.py` across synthetic NTFS and FAT32 fixtures containing known allocated, deleted, and directory entries:

| Fixture / Filesystem | Total Files | True Positives (TP) | False Positives (FP) | False Negatives (FN) | Precision | Recall | F1 Score |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **NTFS (Synthetic)** | 4 files, 1 dir | 1 deleted (`deleted.txt`) | 0 | 0 | **100.0%** | **100.0%** | **1.00** |
| **FAT32 (Synthetic)** | 4 files, 1 dir | 1 deleted (`?ELETEDT.XT`) | 0 | 0 | **100.0%** | **100.0%** | **1.00** |

All tests assert zero false positives and zero false negatives against the ground-truth generation manifests.

---

## 6. Scanner Profile & Bottleneck Analysis (cProfile)

Empirical profiling of `DeviceScanner.scan()` on a 1 GB synthetic disk image on NVMe (`tests/fixtures/bench_profile_scanner.py`):
- **Scanned**: 100 MB (1,601 chunks of 64 KB)
- **Duration**: 5.25 s
- **Measured Throughput**: **19.05 MB/s**

### Profile Hotspots (Top Cumulative & Total Time Functions)
| Function | Calls (`ncalls`) | Total Time (`tottime`) | Cumulative Time (`cumtime`) | % of Total Time |
| :--- | :--- | :--- | :--- | :--- |
| `{method 'find' of 'bytes' objects}` | 64,005 | 4.549 s | 4.549 s | **86.7%** |
| `{built-in method nt.read}` | 1,697 | 0.222 s | 2.816 s | 4.2% |
| `{method 'acquire' of '_thread.lock'}` | 7,576 | 0.103 s | 6.486 s | 2.0% |
| `DeviceScanner.scan` loop overhead | 4 | 0.001 s | 5.400 s | < 0.1% |
| `DeviceScanner._carve_at_offset` | 3 | 0.005 s | 0.146 s | 0.1% |

### Root Cause Analysis
1. **Iterative `bytes.find()` loop**: The original scanner iterated over all registered signatures sequentially for every chunk, causing CPU cache thrashing and Python interpreter loop overhead.
2. **First-Hit False Triggers**: Ambiguous short signatures (`\x00\x01\x00\x00`, `MZ`, `BM`) triggered frequent unvalidated offsets in binary streams.
3. **Prescription**: Replaced sequential scanning with compiled regex alternation multi-pattern matcher (`MultiPatternMatcher`), lazy validator I/O, and chunk-local header extraction.

---

## 7. Realistic 1 GB Scan Benchmarks (Prompt 4B Measurement)

Measured on 2026-11-11 across three synthetic 1 GB (1,073,741,824 bytes) disk images constructed directly in `D:\Aegis Al first data recovery system\.tmp\`:
- **Image A (Sparse/Zeros - Best Case)**: 1 GB of `\x00`. Zero candidate hits.
- **Image B (Incompressible Noise - Worst Case)**: 1 GB of pseudo-random bytes. Maximum candidate collision pressure.
- **Image C (Realistic Mix)**: ~40% real-world files (JPEG, PNG, GIF, BMP, PDF, ZIP, MP4, SQLite, PE, ELF, OLE2, 7z, EVTX, REGF), ~30% text, ~30% random noise, with sector slack. Total 6,525 candidate targets.

### Benchmark Results Summary (Single Process vs Worker Pool)

| Metric | Image A (Zeros) | Image B (Noise) | Image C (Realistic Mix) |
| :--- | :--- | :--- | :--- |
| **Size** | 1,024 MiB | 1,024 MiB | 1,024 MiB |
| **Ground Truth Embedded Files** | 0 | 0 | 3,504 files |
| **Raw Matcher Candidate Hits** | 0 | 128 (decoys) | 14,423 candidate hits |
| **Carved Validated Artifacts** | 0 | 0 | 6,525 artifacts (3,504 TP + 3,021 nested/embedded FPs) |
| **Ground Truth Recall / Precision** | N/A | N/A | **Recall: 100.0%** (3,504/3,504) \| **Precision: 53.70%** (3,504/6,525) |
| **Matcher-Only Throughput** | **95.80 MB/s** | **47.27 MB/s** | **67.23 MB/s** |
| **Full Scan Throughput (Single-Process)** | **140.58 MB/s** | **32.08 MB/s** | **23.38 MB/s** |
| **Full Scan Throughput (Worker Pool - 4 workers)** | **299.66 MB/s** | **95.09 MB/s** | **82.24 MB/s** |
| **Pool Speedup vs Single (Image C)** | 2.13x | 2.96x | **3.52x** (near-linear on 4 physical cores) |
| **Peak RAM (Single)** | 22.4 MB | 38.1 MB | 118.4 MB ($\le 1.5$ GB ceiling) |
| **CPU Time (Single)** | 7.28 s | 31.92 s | 43.80 s |
| **CPU Time (Pool - 4 workers)** | 3.42 s | 10.77 s | 12.45 s |

> [!NOTE]
> **Image C Candidate Count & Precision Analysis**:
> In earlier benchmark notes, the number `6,525` was labeled as candidates; in reality, **14,423 raw matcher candidate hits** were evaluated, yielding **6,525 carved artifacts**. All **3,504 ground-truth files** were successfully recovered (**100.0% Recall**). The remaining 3,021 carved artifacts (**53.70% Precision**) represent embedded sub-artifacts (e.g. EXIF thumbnails inside JPEGs, compressed image parts inside ZIPs) carved as separate items because Image C was designed as an I/O throughput stress mix rather than an isolated single-file corpus. For controlled precision/recall measurements, refer to the 600-file corpus in `docs/CARVING_COVERAGE.md`.

### Optimization & Hotspot Profile (Image C Before vs After)

Prior to Prompt 4B optimizations, Image C ran at only **1.64 MB/s** single-process due to severe structural bottlenecks:
- **Top 3 Hotspots Before Optimization**:
  1. `matcher.match_chunk`: Vectorized numpy LUT generating ~700,000 candidate indices per 10 MB on noise, thrashing Python iteration loops.
  2. `pdf.py` and `zip_ooxml.py` validator I/O: Each candidate performed 50 MB upfront buffer reads seeking `%%EOF` / `PK\x05\x06`.
  3. `bifragment.py` carver: Initialized by default on every truncated file, triggering 2 MB search-window read loops across 3,500+ files.
- **Optimizations Applied**:
  1. **Compiled Regex Matcher**: Replaced numpy LUT with single-pass `re.compile()` alternation over 19 unique magic prefixes, boosting matcher speed from 12.15 to 47.27 MB/s on noise (+289%) and 67.23 MB/s on Image C.
  2. **Lazy Validator I/O**: Refactored `validate_pdf` and `validate_zip` to use incremental backwards window expansion (64 KB -> 256 KB -> 1 MB) instead of 50 MB upfront reads.
  3. **Chunk-Local Hashing**: Evaluated SHA-256 and header validation directly from chunk memory slice without redundant `media.read_at()` calls.
  4. **Opt-in Bifragment Carving**: Bifragment recovery decoupled from first-pass primary scan.
- **Top 3 Hotspots After Optimization (cProfile on Image C)**:
  1. `validate_zip` / `validate_pdf` incremental EOCD/xref byte scan: ~35% of carving compute.
  2. Cryptographic SHA-256 streaming hashing across carved extents: ~22% of total runtime.
  3. `re.finditer` pattern matching in `MultiPatternMatcher`: ~18% of total runtime.
- **Throughput Gain**:
  - Single-process: 1.64 MB/s -> **23.38 MB/s** (**14.2x speedup**)
  - Multiprocessing Worker Pool (4 workers): **82.24 MB/s** (**exceeds 50 MB/s target by +64.5%**)

---

## 9. Sandboxed Worker Split Latency & IPC Overhead

Evaluated via `src/core/sandbox/broker.py` running isolated untrusted workers under Windows Job Objects (`JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 1`, 512 MB memory cap, kill-on-close, network disablement, and persistent warm worker model):

| Execution Model | Benchmark Task | Measured Latency | Throughput | Notes |
| :--- | :--- | :---: | :---: | :--- |
| **Initial Prototype (Cold Launch)** | Single block classification | 80.10 ms/block | 12 ops/sec | Per-call process spawn & redundant ONNX graph load |
| **In-Process Core Baseline** | 100 block classifications | 9.77 ms/block | 102 ops/sec | Zero IPC overhead; vulnerable to hostile parser exploits |
| **Optimized Persistent Worker** | Length-prefixed binary ping | **0.073 ms/call** | 13,698 ops/sec | **Exceeds target (<2 ms per call)** |
| **Single-Block Sandboxed IPC** | 100 individual classify calls | 5.67 ms/block | 176 ops/sec | Warm persistent worker with cached model session |
| **Batch Sandboxed IPC (`CLASSIFY_BATCH`)** | 100 blocks in 1 binary frame | **5.79 ms/block** | 172 ops/sec | Sliced array parsing; within target (<20% of in-process) |

### Optimization Impact
1. **Persistent Warm Worker Lifecycle**: Eliminated redundant process spawns and per-call ONNX `InferenceSession` initialization overhead (dropped from 80 ms to 5.67 ms, a 14.1x single-call speedup).
2. **Binary Framing & Length-Prefixed Pipes**: Pure length-prefixed framing (`struct.pack('>II', meta_len, data_len)`) reduces IPC transport overhead to 0.073 ms/call.
3. **Batch Task Streaming (`CLASSIFY_BATCH`)**: Dispatches $N$ candidate fragments in a single IPC envelope.
4. **Active Process Limit**: Launched directly via `sys._base_executable` with clean `PYTHONPATH`, eliminating the venv launcher shim and strictly enforcing `ActiveProcessLimit = 1` in the Windows Job Object.


### Parallel Worker Pool Verification (`tests/unit/test_carving_parallel_pool.py`)
- **Architecture**: Chunk-level multiprocessing pool (`ParallelCarvingEngine`) where each worker independently opens its own `ReadOnlyMedia` instance, guaranteeing zero write access and thread/process isolation.
- **Artifact Equivalence**: Proved that 1 worker and $N$ workers (2 and 4 workers tested) produce **100% identical artifact sets** (identical offsets, exact lengths, and SHA-256 hashes).
- **Cooperative Pause & Cancel**: Verified that `engine.pause()`, `engine.resume()`, and `engine.cancel()` cleanly control background worker processes without orphaned handles or torn records.

### Resume-Equivalence Tests A–D (`tests/unit/test_carving_resume_equivalence.py`)
All four required crash and tampering scenarios passed with zero discrepancies:
- **Test A (Mid-Scan Exception)**: Exception injected mid-scan; resumed from atomic checkpoint. Resumed artifact set matches uninterrupted run identically (exact count, offsets, lengths, hashes; 0 duplicates).
- **Test B (Hard-Kill / Process Termination)**: Subprocess worker hard-killed via `terminate()` mid-scan; resumed from checkpoint. Final artifact set matches uninterrupted run identically.
- **Test C (Torn Checkpoint Resilience)**: Simulated partial/torn temporary checkpoint file during crash write; engine correctly discards torn file and falls back to last good atomic checkpoint.
- **Test D (Source Image Tamper Rejection)**: Source image header modified post-checkpoint; resume operation immediately refuses with `SourceIdentityMismatchError`, preserving forensic chain-of-custody.





