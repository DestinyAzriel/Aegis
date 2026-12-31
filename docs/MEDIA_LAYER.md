# AegisRecover Media Access Layer Architecture

## 1. Overview & Forensic Principle

In accordance with **AGENTS.md Non-Negotiable #1: SOURCE MEDIA IS SACRED**, source drives and disk images must never be opened with write access under any circumstances.

Prior to this implementation (see ISSUE-003 in `docs/ISSUES.md`), raw media access was scattered across `scanner.py`, `reader.py`, `partition.py`, and `server.py`, opening paths with ad-hoc `open(path, 'rb')` or `CreateFileW` calls without guaranteed sector alignment or write prohibition.

The media access layer (`src/core/media/`) establishes a single, verified choke point through which all source media operations must pass.

---

## 2. Package Architecture

```
src/core/media/
├── __init__.py      # Public exports: open_media, ReadOnlyMedia, exceptions
├── base.py          # ReadOnlyMedia abstract base class with alignment & prefetch logic
├── factory.py       # open_media() factory with format detection & audit logging
├── errors.py        # Forensic exceptions with Simple Mode plain-language hints
├── image.py         # RawImageMedia: flat disk images (.dd, .raw, .img, .bin, .iso)
├── physical.py      # PhysicalDriveMedia: Direct unbuffered Windows block I/O
├── segmented.py     # SegmentedRawMedia: split raw images (.001, .002, ...)
├── memory.py        # MemoryMedia: test double backed by immutable byte buffer
├── ewf.py           # EWFMedia stub: raises NotSupportedYet (future libewf)
└── vmdk.py          # VMDKMedia stub: raises NotSupportedYet (future VMDK)
```

### Class Hierarchy
```
ReadOnlyMedia (ABC)
├── MemoryMedia         (In-memory byte buffer for tests)
├── RawImageMedia       (Flat file handle with os.O_RDONLY | os.O_BINARY)
│   └── (wrapped by) SegmentedRawMedia (Virtual concatenation of .001/.002/...)
├── PhysicalDriveMedia  (Direct unbuffered Win32 CreateFileW with GENERIC_READ)
├── EWFMedia            (Stub: raises NotSupportedYet)
└── VMDKMedia           (Stub: raises NotSupportedYet)
```

---

## 3. Core Guarantees & Contracts

### A. Immutable Read-Only Surface
`ReadOnlyMedia` structurally eliminates write capabilities. Calling `write()`, `writelines()`, `truncate()`, or `flush()` raises an immediate `AttributeError`:
```python
def write(self, *args, **kwargs):
    raise AttributeError("ReadOnlyMedia has no write capability. Source media is sacred.")
```
Unit-tested in `tests/unit/test_media_layer.py::TestWriteBan`.

### B. Sector Alignment Guarantee
`read_at(offset, length) -> bytes` accepts **any** arbitrary byte offset and length. Internally, it:
1. Calculates aligned start: `aligned_start = (offset // sector_size) * sector_size`
2. Calculates aligned end: `aligned_end = ((offset + length + sector_size - 1) // sector_size) * sector_size`
3. Reads aligned sectors via subclass hook `_read_aligned(aligned_start, aligned_length)`
4. Slices back to the exact requested range: `raw[offset - aligned_start : offset - aligned_start + length]`
5. Clamps strictly to media EOF (never returns out-of-bounds bytes).

### C. Direct Unbuffered I/O (Windows Physical Drives)
`PhysicalDriveMedia` enforces:
- `GENERIC_READ` access mask only (write flags strictly omitted).
- `FILE_FLAG_NO_BUFFERING | FILE_FLAG_RANDOM_ACCESS` to bypass OS page cache and read directly from drive controller.
- 4096-byte memory alignment allocated via `_allocate_aligned_buffer()` using `ctypes.create_string_buffer()`.
- Sector geometry detection supporting both **512e** (logical: 512, physical: 4096) and **4Kn** (logical: 4096, physical: 4096) via `IOCTL_DISK_GET_DRIVE_GEOMETRY_EX` and `IOCTL_STORAGE_QUERY_PROPERTY`.

### D. Bad Sector Isolation & Fault Tolerance
When a bad sector or read fault occurs:
1. Retries the read up to `retry_count` times (default: 3).
2. If multi-sector read fails, bisects the range down to individual sectors to isolate the exact failing LBA.
3. Records unreadable ranges in `read_error_map`.
4. Fills bad sectors with placeholder bytes (`0x00` default) and continues scanning without throwing unhandled exceptions.

### E. Memory Ceiling & Prefetch Queue Bound
The background prefetch worker uses a strictly bounded queue (`maxsize = 8`):
- **Default chunk size (1 MB)**: $8 \times 1\text{ MB} = 8.0\text{ MB}$ buffered RAM.
- **Maximum recommended chunk size (8 MB)**: $8 \times 8\text{ MB} = 64.0\text{ MB}$ buffered RAM.
- Hard bound: $\le 64\text{ MB}$, consuming $<4.3\%$ of the platform's 1.5 GB memory budget.

---

## 4. Static Enforcement: AST Guard

To prevent regressions, `tests/security/test_no_direct_media_open.py` runs an AST analysis across every `.py` file in `src/`.

Any module calling `open(...)`, `os.open(...)`, `Path.open(...)`, or `CreateFile*()` on source media variables outside the authorized media layer is rejected:

```powershell
pytest tests/security/test_no_direct_media_open.py -v
```

Legitimate output artifact writers (e.g., file restore, report generation, audit logging) must be listed in `ALLOWLISTED_MODULES` with justification and include an explicit inline comment:
```python
# ALLOWLISTED: destination writer
```

---

## 5. Adding New Media Formats (e.g., EWF / VMDK)

To add support for a new forensic container format:
1. Implement a new subclass in `src/core/media/<format>.py` inheriting from `ReadOnlyMedia`.
2. Implement required abstract methods: `size`, `sector_size`, `physical_sector_size`, `identity`, `is_physical`, `_read_aligned()`, `close()`.
3. Register the file extension in `src/core/media/factory.py` in the `open_media()` dispatch table.
4. Add unit tests in `tests/unit/test_media_layer.py`.

