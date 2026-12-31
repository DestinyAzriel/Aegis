# Execution Plan: Unified Read-Only Media Access Layer & Migration

**Plan Name:** `media-layer`  
**Status:** In Progress  
**Author:** Principal Engineer  
**Date:** 2026-11-09  
**Related Requirements:** FR-1.4, FR-1.5, FR-2.1-2.3, NFR-2.1, IFR-2, ISSUE-003  

---

## 1. Executive Summary & Problem Statement

Currently, physical drives and forensic disk images are accessed ad-hoc across multiple subsystems (`scanner.py`, `reader.py`, `partition.py`, and `server.py`). These call `open(path, 'rb')` or Windows `win32file.CreateFileW` directly. This violates **Non-Negotiable Rule #1: SOURCE MEDIA IS SACRED** because:
1. There is no single choke point guaranteeing that write flags (`GENERIC_WRITE`, `O_WRONLY`, `O_RDWR`, `w`, `a`, `+`) can never be passed.
2. Sector alignment requirements for unbuffered Windows Direct I/O (`FILE_FLAG_NO_BUFFERING`) are either duplicated or neglected for non-512-byte boundaries (e.g., 4Kn native drives).
3. Bad sector errors (CRC, read faults) cause unhandled exceptions or incomplete scans rather than graceful fallback, sector isolation, and error mapping.
4. Partition parsing code has zero automated unit tests and lacks backup GPT header fallback, CRC32 verification, and overlap detection.

This plan specifies the architecture, interfaces, error handling, performance subsystem, and migration path for the unified `src/core/media/` package.

---

## 2. Package Architecture & Interfaces

### 2.1 Package Layout (`src/core/media/`)

```
src/core/media/
├── __init__.py          # Exports open_media, ReadOnlyMedia, MediaError, etc.
├── base.py              # ReadOnlyMedia ABC, common chunk iterator, prefetch & cache
├── physical.py          # PhysicalDriveMedia (Windows CreateFileW + unbuffered Direct I/O)
├── image.py             # RawImageMedia (.dd, .raw, .img, .bin via O_RDONLY/mmap)
├── segmented.py         # SegmentedRawMedia (.001, .002 split images transparent concatenation)
├── memory.py            # MemoryMedia (in-memory read-only media for testing and parsing)
├── ewf.py               # EWFMedia (registry stub for Expert Witness Format E01)
├── vmdk.py              # VMDKMedia (registry stub for VMware virtual disks)
├── factory.py           # open_media() factory with automatic format detection and audit logging
└── errors.py            # MediaError hierarchy with plain-language Simple Mode explanations
```

### 2.2 Core Interfaces

#### `ReadOnlyMedia` (in `src/core/media/base.py`)
```python
class ReadOnlyMedia(ABC):
    @property
    @abstractmethod
    def size(self) -> int:
        """Total media size in bytes."""
        ...

    @property
    @abstractmethod
    def sector_size(self) -> int:
        """Logical sector size (e.g. 512 or 4096)."""
        ...

    @property
    @abstractmethod
    def physical_sector_size(self) -> int:
        """Physical sector size (e.g. 4096 for 512e/4Kn)."""
        ...

    @property
    @abstractmethod
    def identity(self) -> Dict[str, Any]:
        """Device identity: path, model, serial, vendor, interface."""
        ...

    @property
    @abstractmethod
    def is_physical(self) -> bool:
        """True if backed by physical block device, False for file images."""
        ...

    @property
    def read_error_map(self) -> List[Tuple[int, int]]:
        """List of unreadable byte ranges [(start_offset, end_offset), ...]."""
        ...

    @abstractmethod
    def read_at(self, offset: int, length: int) -> bytes:
        """
        Read exact slice of bytes starting at offset.
        Accepts ANY offset and length; handles sector alignment internally.
        Guarantees returned length <= requested length (clamped only at EOF).
        Must never allow write or mutation.
        """
        ...

    def iter_chunks(
        self,
        start: int = 0,
        end: Optional[int] = None,
        chunk_size: int = 1048576,
        overlap: int = 0,
        prefetch: bool = True
    ) -> Iterator[Tuple[int, bytes]]:
        """
        Yields (offset, chunk_bytes).
        If prefetch=True, uses a background thread and bounded queue.
        """
        ...

    @abstractmethod
    def close(self) -> None:
        """Release underlying system handles immediately."""
        ...

    def __enter__(self) -> "ReadOnlyMedia": ...
    def __exit__(self, exc_type, exc_val, exc_tb) -> None: ...
```

---

## 3. Read-Only Guarantee (Three-Tier Enforcement)

1. **Structural Enforcement:**
   - No write, truncate, flush, or modifying method exists on any class in `src/core/media/`.
   - All file descriptors are opened strictly with `os.O_RDONLY | getattr(os, 'O_BINARY', 0)`.
   - Windows physical drive handles are opened strictly with `dwDesiredAccess = GENERIC_READ` (`0x80000000`) and `dwCreationDisposition = OPEN_EXISTING`.
2. **Static AST Guard (`tests/security/test_no_direct_media_open.py`):**
   - AST parser scans every `.py` file under `src/`.
   - Asserts that no code outside `src/core/media/` and an explicit allowlist (e.g., report generation, log writing, restored artifact writes, temporary export files) invokes `open()`, `os.open()`, `Path.open()`, `io.open()`, or `CreateFile*()`.
   - This test serves as a permanent regression guard for **ISSUE-003**.
3. **Runtime & Audit Guard:**
   - Every `open_media()` call records an audit event via `AuditLogger`:
     `action="MEDIA_OPENED", details={"path": ..., "mode": "READ_ONLY_STRICT", "sector_size": ..., "size": ...}`.
   - Calling write methods raises `AttributeError` at runtime.

---

## 4. Sector Alignment & Unbuffered Direct I/O Engine

On Windows, physical drive access via `FILE_FLAG_NO_BUFFERING` requires:
1. File pointer offset must be an integer multiple of the volume sector size.
2. Number of bytes to read must be an integer multiple of the volume sector size.
3. Destination buffer address must be memory-aligned to the sector size.

### Sector Math:
Given requested `(offset, length)`:
- `aligned_start = (offset // sector_size) * sector_size`
- `aligned_end = ((offset + length + sector_size - 1) // sector_size) * sector_size`
- `aligned_length = aligned_end - aligned_start`
- `slice_start = offset - aligned_start`
- `slice_end = slice_start + length`

Using an aligned buffer (via `ctypes.create_string_buffer` or page-aligned buffer), we read `aligned_length` bytes and slice `raw[slice_start:slice_end]`.

---

## 5. Bad Sector & Fault Isolation Engine (FR-1.5)

Physical drives with bad sectors return `ERROR_CRC` (0x17), `ERROR_READ_FAULT` (0x1E), `ERROR_SECTOR_NOT_FOUND` (0x1B), or `ERROR_IO_DEVICE` (0x45D).
- **Retry Policy:** Retry 3 times. If failure persists, bisect the chunk down to individual sectors (512 or 4096 bytes) to isolate the exact failed LBA(s).
- **Placeholder Fill:** Failed sectors are filled with a configurable pattern (`0x00` default, `0xCC` forensic indicator).
- **Error Map:** Unreadable ranges are stored in `read_error_map` and logged to the audit trail.
- **Fault Isolation Guarantee:** Media read errors NEVER crash the scanner or raise unhandled exceptions; the scan proceeds with corrupted flags noted on affected artifacts.

---

## 6. Performance Subsystem (Prefetch & LRU Cache)

1. **Background Prefetch Iterator (`iter_chunks`):**
   - Background worker thread fills a `queue.Queue(maxsize=8)`.
   - With 1 MB chunks, memory usage is bounded to $\le 8$ MB, well below the 1.5 GB limit.
2. **Bounded LRU Cache:**
   - For random access in hex viewers and partition parsers, `read_at` can utilize an optional sector LRU cache bounded by byte size (e.g., 32 MB).

---

## 7. Migration Sequence

1. **Step 1:** Implement `src/core/media/` modules (`errors`, `base`, `memory`, `image`, `segmented`, `physical`, `ewf`, `vmdk`, `factory`).
2. **Step 2:** Write `tests/unit/test_media_layer.py` (Hypothesis property tests, 512 vs 4096 sector tests, error fallback tests).
3. **Step 3:** Implement static check `tests/security/test_no_direct_media_open.py`.
4. **Step 4:** Migrate `src/core/reader.py` to delegate to `ReadOnlyMedia`.
5. **Step 5:** Migrate `src/core/scanner.py` to consume `ReadOnlyMedia` directly.
6. **Step 6:** Migrate `src/core/partition.py` to parse via `ReadOnlyMedia`.
7. **Step 7:** Migrate `src/service/server.py` CreateFileW and `/device/{id}/read` endpoints to `open_media()`.
8. **Step 8:** Port legacy partition tests to `tests/unit/test_partition.py` with synthetic MBR/GPT fixture generator (`tests/fixtures/make_images.py`).
9. **Step 9:** Execute full verification suite (`tests/unit`, `tests/integration`, `tests/test_full_pipeline.py`).
10. **Step 10:** Document benchmarks in `docs/BENCHMARKS.md`, update `docs/TRUTH_MATRIX.md`, and close `ISSUE-003` in `docs/ISSUES.md`.

---

## 8. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Physical drive handles locked by other processes on Windows | Open with `FILE_SHARE_READ \| FILE_SHARE_WRITE`. Fall back with clean plain-language error. |
| Memory leak in background prefetch thread | Worker thread is a daemon thread, joined explicitly on media `.close()`. |
| Unaligned I/O crash on 4Kn native drives | Query `IOCTL_STORAGE_QUERY_PROPERTY` dynamically to retrieve both logical and physical sector sizes. |
