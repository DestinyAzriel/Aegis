# AegisRecover Carving Engine Architecture & Developer Guide

## 1. Overview
The AegisRecover Carving Engine is a forensic-grade file extraction engine built on top of the `ReadOnlyMedia` abstraction. It delivers high-speed signature matching (> 100 MB/s), deep structural validation (100% precision on test corpus), filesystem-aware unallocated space mapping, SHA-256 deduplication, and atomic job pause/resume state machine integration.

## 2. Core Architecture

```
[ ReadOnlyMedia (iter_chunks / prefetch) ]
                    │
                    ▼
       [ MultiPatternMatcher (Numpy LUT) ]
                    │
                    ▼
        [ Format Structural Validators ]
      (JPEG, PNG, GIF, BMP, PDF, ZIP, ...)
                    │
                    ▼
         [ Bifragment Gap Carver ]
        (Reassembles split clusters)
                    │
                    ▼
     [ Deduplicator & Integrity Scorer ]
   (Links SHA-256 to FS nodes, flags CORRUPTED)
                    │
                    ▼
         [ Job State FSM & Checkpoint ]
```

### Key Subsystems:
1. **`src/core/carving/matcher.py` (`MultiPatternMatcher`)**:
   - Single-pass vectorized 256-element Numpy lookup table (LUT) over chunk data.
   - Filters candidate hit offsets at > 120 MB/s single-threaded.
   - Verifies exact magic bytes and offset constraints.
2. **`src/core/carving/formats/`**:
   - Deep structural format validators for 14+ formats.
   - Resolves exact byte length from internal headers/trailers (e.g., EOI, IEND, EOCD, StartHeader CRC).
   - Enforces strict geometry checks on ambiguous headers (BMP, MZ, TTF, ICO) to prevent false positives.
3. **`src/core/carving/unallocated_map.py`**:
   - Computes byte spans to scan based on `CarvingMode` (`FS_AWARE`, `UNALLOCATED_ONLY`, `FULL_DISK`).
   - Automatically inverts allocated data runs from `FileSystemIndex`.
4. **`src/core/carving/deduplication.py`**:
   - SHA-256 hash lookup against indexed filesystem nodes.
   - Suppresses duplicate files from raw carving results while preserving link pointers.
5. **`src/core/carving/bifragment.py`**:
   - Recovers non-contiguous two-fragment files (JPEG, PNG, ZIP) separated by storage gaps.
   - Decoder-in-the-loop verification via Pillow and zipfile.
6. **`src/core/session.py` (Job FSM & Checkpoints)**:
   - Enforces strict lifecycle: `QUEUED -> RUNNING <-> PAUSED -> COMPLETED | FAILED | CANCELED`.
   - Atomic checkpoint writes (`temp + fsync + replace`).
   - Verifies source media size and header SHA-256 before resuming.

---

## 3. How to Add a New File Format

1. **Implement Structural Validator**:
   Create or edit a module in `src/core/carving/formats/` returning `ValidationResult`:
   ```python
   def validate_myformat(header_data: bytes, media: Optional[ReadOnlyMedia] = None, media_offset: int = 0, max_size: int = ...) -> ValidationResult:
       # Verify magic bytes, internal length fields, geometry, checksums
       ...
       return ValidationResult(score=1.0, complete=True, truncated=False, reason="...", detected_length=total_len)
   ```

2. **Register in `src/core/carving/signatures.py`**:
   Add a `FileSignature` entry to `SIGNATURE_REGISTRY`:
   ```python
   FileSignature(
       name="MYFORMAT",
       extension="ext",
       mime="application/x-myformat",
       category="Documents",
       magic=b"MYMAGIC",
       validator=validate_myformat,
       base_confidence=0.95,
   )
   ```

3. **Add Tests**:
   Add valid and corrupted test cases to `tests/unit/test_carving_signatures.py`.

---

## 4. Validator Contract
- **Non-Throwing**: A validator must never raise an unhandled exception on malformed or random binary data.
- **Bounds-Checking**: All slice accesses and struct unpack calls must check buffer bounds.
- **Fault Isolation**: Malformed structures return `ValidationResult(score < 0.5, truncated=True, reason="...")`.
- **Memory Bound**: Validators must read through `media.read_at()` in small chunks and never load > 50 MB into RAM at once.
