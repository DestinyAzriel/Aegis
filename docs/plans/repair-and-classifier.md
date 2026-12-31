# Architectural Plan: Structural File Repair & Honest Fragment Classification

**Document:** `docs/plans/repair-and-classifier.md`  
**Date:** 2026-11-11  
**Author:** Principal Engineer, AegisRecover  
**Status:** Approved for Implementation  
**Standard:** NIST SP 800-86 / ISO/IEC 27037 / AGENTS.md Forensic Non-Negotiables  

---

## 1. Executive Summary & Purpose

This architectural plan defines the technical roadmap for completing Prompt 4B closure and Prompt 5 requirements:
1. **Carving Validation Gaps (Step 0):**
   - Independent oracle evaluation of the 600-file carved corpus (Pillow, zipfile, sqlite3, pypdf, struct-level checks).
   - Real-sample harness with `AEGIS_REAL_SAMPLES_DIR` support.
   - Deep upgrades for GZIP (deflate stream walk + CRC/ISIZE) and RAR4/5 (block-header CRC walk); corpus inclusion or calibration for MP3 and RIFF.
   - Transparent explanation and ground-truth validation of the 1 GB Image C benchmark.
   - Parallel boundary edge-case tests (headers at $N-1, N, N+1$, straddling chunks).
2. **Non-Destructive Structural Repair Subsystem (Steps 1, 2, 3):**
   - Clean architectural replacement of placeholder repairers with a formal interface in `src/core/repair/base.py`.
   - Five genuine structural repairers: JPEG, PNG, ZIP/OOXML, PDF, and SQLite.
   - Strict invariants: source media and original carved artifacts are **never modified**; repairs write to new artifacts via secure path resolvers; every action is hashed (SHA-256 + BLAKE3) and cryptographically audited.
   - Verification status is binary and honest: `REPAIRED_VERIFIED` is granted **only** if an independent decoder fully loads the output without errors; otherwise `REPAIRED_PARTIAL` (with explicitly stated recovered fraction) or `FAILED`.
   - Comprehensive mutator library (`tests/fixtures/corrupt.py`) and empirical coverage matrix published in `docs/REPAIR_COVERAGE.md`.
3. **Honest AI Fragment Classifier (Step 4):**
   - Eradicate the hardcoded `"unknown"` stub in `src/ai/classifier.py`.
   - File-split (never block-split) dataset builder producing 512-byte and 4096-byte labelled blocks across 13 classes.
   - Heuristic baseline with entropy, ASCII, zero-ratio, byte-stuffing, and bigram features evaluated on held-out test data.
   - Offline, CPU-only ML model trained deterministically, exported to ONNX, and benchmarked on test data.
   - **Ship Rule:** Shipped as the production classifier only if it outperforms the heuristic baseline by a clear margin ($\ge 5\%$ macro-F1); otherwise the heuristic is deployed and labeled `heuristic-v1`.
   - Measured A/B test of bifragment scoring with classifier priors.

---

## 2. Architecture & Module Layout

```
src/
├── core/
│   ├── carving/
│   │   ├── engine.py                  # Chunk-local evaluation & media coordination
│   │   ├── parallel.py                # Multiprocessing pool with boundary overlap
│   │   ├── matcher.py                 # Multi-pattern regex alternation
│   │   ├── bifragment.py              # Gap reassembly with classifier prior
│   │   └── formats/
│   │       ├── archive.py             # Upgraded GZIP & RAR block-CRC walkers
│   │       ├── audio.py               # Calibrated MP3 sync frame walker
│   │       └── media_container.py     # Upgraded RIFF size & FourCC validator
│   └── repair/
│       ├── __init__.py                # Public exports: RepairManager, BaseRepairer
│       ├── base.py                    # Diagnosis, RepairResult, BaseRepairer contract
│       ├── manager.py                 # Auto-repair orchestrator, timeout & memory bounds
│       ├── jpeg_repair.py             # Marker walker, Annex K DHT injection, grey-fill
│       ├── png_repair.py              # Chunk CRC recalculation, IDAT zlib salvage, IEND synth
│       ├── zip_repair.py              # Local header walk, ZIP64/bit3, CD/EOCD rebuild, OOXML XML check
│       ├── pdf_repair.py              # Object scan, xref/trailer synthesis, pypdf validation
│       └── sqlite_repair.py           # Header fix, page padding, B-tree leaf salvage into new DB
├── ai/
│   ├── classifier.py                  # Unified interface returning {label, conf, alts, method}
│   ├── heuristic.py                   # Heuristic rule-based block classifier
│   ├── model.onnx                     # Versioned offline ONNX model (if ship rule satisfied)
│   └── features.py                    # Extended feature extractor (entropy, bigrams, stuffing)
ml/
├── README.md                          # Dataset provenance, class definitions, licenses
├── build_dataset.py                   # Deterministic file-split corpus generator (512B / 4096B)
├── train.py                           # Reproducible training & ONNX export script
├── evaluate.py                        # Held-out evaluation, confusion matrix, calibration
└── models/                            # Trained artifacts & metadata
tests/
├── fixtures/
│   ├── corrupt.py                     # Deterministic corruption mutators library
│   └── make_carve_images.py           # Multi-format corpus & boundary image generators
└── unit/
    ├── test_carving_oracle_check.py   # Step 0a: Independent decoder agreement suite
    ├── test_carving_parallel_boundary.py # Step 0e: Worker chunk boundary tests
    ├── test_repair_all.py             # Step 3: Mutator test matrix across all 5 repairers
    ├── test_repair_fuzz.py            # Step 3: Hypothesis fuzzing & bounded memory
    └── test_ai_classifier.py          # Step 4: Classifier unit & held-out test assertions
docs/
├── REPAIR.md                          # Structural repair architectural guide
├── REPAIR_COVERAGE.md                 # Empirical repair matrix per format & corruption mode
├── TEST_CORPUS.md                     # External corpus & real-sample documentation
├── ml/
│   └── MODEL_CARD.md                  # Honest capabilities, failure modes, calibration
└── TRUTH_MATRIX.md                    # Calibrated system requirements & statuses
```

---

## 3. Step-by-Step Implementation Roadmap

### Step 0: Carving Validation Carry-Over
1. **Independent Oracle Check (`test_carving_oracle_check.py`):**
   - Execute independent decoders across all 600 files in the large-scale corpus:
     - JPEG, PNG, GIF, BMP: Pillow (`Image.open(BytesIO(data)).load()`, `LOAD_TRUNCATED_IMAGES=False`).
     - ZIP / OOXML: `zipfile.ZipFile.testzip()`, plus OOXML `[Content_Types].xml` presence.
     - SQLite: `sqlite3.connect(":memory:")` followed by `PRAGMA integrity_check`.
     - PDF: `pypdf.PdfReader` checking `len(reader.pages) > 0` and page stream decompression.
     - OLE2: `olefile.isOleFile` and directory traversal.
     - PE / ELF / EVTX / REGF / 7z: Struct-level binary parser verification.
   - Log agreement percentage and fail test on any discrepancy.
2. **Real-Sample Harness Support:**
   - Detect `AEGIS_REAL_SAMPLES_DIR`. If present, read-only traverse and interleave real samples into test images. If absent, cleanly log notice and skip.
3. **Format Upgrades & Downgrades:**
   - GZIP: Implement deflation stream traversal with `zlib.decompressobj` and 8-byte trailer (`CRC32` + `ISIZE`) length resolution.
   - RAR4/RAR5: Implement block-header CRC walking to end-of-archive marker.
   - RIFF & MP3: Incorporate into the standard accuracy corpus.
   - If any format fails the verification bar, demote to `low-confidence` in `signatures.py`.
4. **Image C Benchmark Clarification:**
   - Document ground truth generation logic for Image C. Confirm whether the 6,525 count was candidates or carved artifacts, and report precision/recall.
5. **Parallel Chunk Boundary Test:**
   - Test signatures positioned at offset $chunk\_size - 1$, $chunk\_size$, and $chunk\_size + 1$.
   - Test files spanning across 2 to 4 worker chunk boundaries. Confirm single-worker and multi-worker output identity.

### Step 1: Repair Framework Architecture (`src/core/repair/`)
- Define `Issue`, `Diagnosis`, `RepairAction`, and `RepairResult` dataclasses in `src/core/repair/base.py`.
- Enforce status enum: `NOT_NEEDED`, `REPAIRED_VERIFIED`, `REPAIRED_PARTIAL`, `FAILED`.
- Non-destructive execution:
  - Input file opened strictly read-only.
  - Output written to sanitized destination path via `resolve_within()`.
  - Link new artifact via `parent_artifact_id`.
  - Cryptographic hashes: compute SHA-256 and BLAKE3 for both original and repaired outputs.
  - Record audit log entry in `AuditLogger`.
- Memory ceiling: bounded streaming with configurable chunk buffer cap (16 MB).
- Fault isolation: uncaught exceptions caught and converted to `RepairResult(status=FAILED, ...)`.

### Step 2: The Five Structural Repairers
1. **JPEG Repairer (`src/core/repair/jpeg_repair.py`):**
   - ITU-T T.81 marker walk.
   - Missing/corrupted DHT: inject standard JPEG Annex K luminance/chrominance tables.
   - Truncated entropy data: insert valid `EOI` (0xFFD9).
   - Incomplete image salvage: Pillow partial decode, render available scanlines, neutral grey fill for remainder, mark `REPAIRED_PARTIAL` with vertical ratio.
2. **PNG Repairer (`src/core/repair/png_repair.py`):**
   - Chunk sequence walk (IHDR $\to$ IDAT $\to$ IEND).
   - Recalculate CRC32 for valid chunks with corrupted CRCs.
   - Truncated IDAT: inflate partial stream via `zlib.decompressobj()`, pad uncompressed rows to full height, re-compress valid IDAT, append synthetic IEND.
3. **ZIP / OOXML Repairer (`src/core/repair/zip_repair.py`):**
   - Scan local file headers (handling bit-3 data descriptors and ZIP64).
   - Deflate and CRC32-verify each payload; rebuild valid Central Directory and EOCD record.
   - For OOXML: verify `[Content_Types].xml` and XML well-formedness.
4. **PDF Repairer (`src/core/repair/pdf_repair.py`):**
   - Scan object definitions `n g obj ... endobj`.
   - Identify `/Catalog`, `/Pages`, and page nodes.
   - Synthesize `/XRef` table and `/Trailer` with correct `startxref` and `%%EOF`.
   - Validate via `pypdf` page traversal.
5. **SQLite Repairer (`src/core/repair/sqlite_repair.py`):**
   - Header field sanity: repair page size, change counter, reserved bytes.
   - Pad file to multiple of page size.
   - Defensive table/leaf page salvage: reconstruct tables into a fresh target database; copy intact records from leaf cells.
   - Validate via `PRAGMA integrity_check`.

### Step 3: Repair Testing & Coverage
- Construct `tests/fixtures/corrupt.py` with parameterized mutators:
  - `truncate_at_ratio(data, ratio)`
  - `zero_byte_range(data, start, length)`
  - `corrupt_header_bytes(data, offsets)`
  - `strip_central_directory(data)` / `strip_pdf_xref(data)`
  - `corrupt_crc(data)`
- Benchmark all 5 repairers against all corruption modes.
- Publish matrix in `docs/REPAIR_COVERAGE.md`.
- Property fuzzing with Hypothesis (`tests/unit/test_repair_fuzz.py`).
- Implement REST API endpoints:
  - `POST /api/artifacts/{id}/repair`
  - `GET /api/artifacts/{id}/repairs`

### Step 4: Honest Fragment Classifier
- **Dataset Creation (`ml/build_dataset.py`):**
  - Partition source files strictly by file (70% train, 15% validation, 15% test).
  - Extract 512-byte and 4096-byte blocks with labels:
    - `JPEG`, `PNG`, `GIF_BMP_RAW`, `PDF`, `ZIP_OOXML`, `MP4_MP3`, `SQLITE`, `PE_ELF`, `OLE2`, `TEXT`, `CODE_STRUCTURED`, `ENCRYPTED_RANDOM`, `ZERO_SPARSE`.
- **Heuristic Baseline (`src/ai/heuristic.py`):**
  - Fast rule engine using Shannon entropy, printable ASCII ratio, zero-density, 0xFF00 marker density, and common byte n-grams.
  - Measure baseline accuracy, precision, recall, and F1 on held-out test data.
- **ML Model Training (`ml/train.py`):**
  - Lightweight scikit-learn model (Random Forest / Gradient Boosting) on engineered feature vectors.
  - Benchmark on held-out test set.
  - Export to ONNX via `skl2onnx` with fixed float32 input shape.
- **Ship Rule Enforcement:**
  - If $F1_{ML} \ge F1_{Heuristic} + 0.05$: ship ONNX model, execute via `onnxruntime`, label `onnx-v1`.
  - Else: ship heuristic classifier, label `heuristic-v1`, keep ML training code in `ml/` for research.
- **Pipeline Integration & A/B Test:**
  - Connect classifier prior into `bifragment.py` reassembly scoring.
  - Measure accuracy on fragmented fixtures with and without classifier.
- **Model Card & Transparency:**
  - Publish `docs/ml/MODEL_CARD.md` documenting class metrics, calibration, inference latency, and honest failure modes.

### Step 5: Documentation & Closure
- Update `docs/REPAIR.md`, `docs/REPAIR_COVERAGE.md`, `ml/README.md`, `docs/ml/MODEL_CARD.md`.
- Calibrate `docs/TRUTH_MATRIX.md` (FR-4.1–4.3, FR-5.1–5.5) and `docs/SRS.md`.
- Update `docs/DEPENDENCIES.md` with package names, versions, and licenses.
- Record all changes in `CHANGELOG.md`.

---

## 4. Verification & Forensic Invariants

1. **Non-Negotiable Zero Write Choke Point:** No repair or classifier code may open source media or original carved files in write mode. AST guard (`tests/security/test_no_direct_media_open.py`) must pass with 100% compliance.
2. **Oracle Independence:** Every `REPAIRED_VERIFIED` assertion must be independently verified by external parsers (Pillow, pypdf, zipfile, sqlite3) within the test harness.
3. **Determinism:** Identical input + identical corruptions = identical repairs and classification outputs.
4. **Memory & Time Bounds:**
   - Peak memory $\le 1.5$ GB across all tests.
   - Individual repair operations capped at 10.0 seconds timeout.

