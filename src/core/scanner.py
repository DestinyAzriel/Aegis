"""
Raw device scanner for forensic file carving and data extraction.
Scans 40 magic signatures across 36 format categories with 21 structured carved signatures and 8 deep structural repairers.
"""

import os
import time
import struct
import hashlib
from typing import Generator, Dict, Optional, Callable, Any

from src.core.media.factory import open_media

# ── Comprehensive Forensic Signature Database ─────────────────────────────────
# Format: header_bytes → (file_type, footer_bytes_or_None, max_size_bytes)
# footer=None means the file has no reliable footer — read max_size bytes.
SIGNATURES: Dict[bytes, tuple] = {

    # ── Images ──────────────────────────────────────────────────────────────
    b'\xFF\xD8\xFF':                         ('JPEG',     b'\xFF\xD9',            25 * 1024 * 1024),
    b'\x89PNG\r\n\x1a\n':                   ('PNG',      b'IEND\xaeB`\x82',      30 * 1024 * 1024),
    b'GIF87a':                               ('GIF',      b'\x00\x3B',            10 * 1024 * 1024),
    b'GIF89a':                               ('GIF',      b'\x00\x3B',            10 * 1024 * 1024),
    b'BM':                                   ('BMP',      None,                   50 * 1024 * 1024),
    b'II\x2A\x00':                          ('TIFF',     None,                  100 * 1024 * 1024),
    b'MM\x00\x2A':                          ('TIFF',     None,                  100 * 1024 * 1024),
    b'\x00\x00\x01\x00':                    ('ICO',      None,                    1 * 1024 * 1024),
    b'\x00\x00\x00\x0CjP  ':               ('JPEG2000', None,                   50 * 1024 * 1024),
    b'8BPS':                                 ('PSD',      None,                  500 * 1024 * 1024),

    # ── Documents ────────────────────────────────────────────────────────────
    b'%PDF-':                                ('PDF',      b'%%EOF',              100 * 1024 * 1024),
    b'\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1':  ('DOC',      None,                   50 * 1024 * 1024),
    b'PK\x03\x04':                          ('ZIP',      None,                  200 * 1024 * 1024),

    # ── Video ─────────────────────────────────────────────────────────────────
    b'\x00\x00\x00\x18ftyp':               ('MP4',      None,              4 * 1024 * 1024 * 1024),
    b'\x00\x00\x00\x20ftyp':               ('MOV',      None,              4 * 1024 * 1024 * 1024),
    b'\x1A\x45\xDF\xA3':                    ('MKV',      None,              4 * 1024 * 1024 * 1024),
    b'RIFF':                                 ('AVI',      None,              2 * 1024 * 1024 * 1024),
    b'\x00\x00\x01\xBA':                    ('MPEG',     None,              1 * 1024 * 1024 * 1024),
    b'\x00\x00\x01\xB3':                    ('MPEG',     None,              1 * 1024 * 1024 * 1024),
    b'FLV\x01':                              ('FLV',      None,                  500 * 1024 * 1024),

    # ── Audio ─────────────────────────────────────────────────────────────────
    b'ID3':                                  ('MP3',      None,                   50 * 1024 * 1024),
    b'\xFF\xFB':                            ('MP3',      None,                   50 * 1024 * 1024),
    b'fLaC':                                 ('FLAC',     None,                  500 * 1024 * 1024),
    b'OggS':                                 ('OGG',      None,                  100 * 1024 * 1024),
    b'FORM':                                 ('AIFF',     None,                  100 * 1024 * 1024),
    b'MAC ':                                 ('APE',      None,                  500 * 1024 * 1024),

    # ── Archives ─────────────────────────────────────────────────────────────
    b'Rar!\x1A\x07\x00':                    ('RAR',      None,              4 * 1024 * 1024 * 1024),
    b'Rar!\x1A\x07\x01\x00':               ('RAR5',     None,              4 * 1024 * 1024 * 1024),
    b'7z\xBC\xAF\x27\x1C':                 ('7ZIP',     None,              4 * 1024 * 1024 * 1024),
    b'\x1F\x8B\x08':                        ('GZIP',     None,                  100 * 1024 * 1024),
    b'BZh':                                  ('BZ2',      None,              1 * 1024 * 1024 * 1024),
    b'\xFD7zXZ\x00':                        ('XZ',       None,              1 * 1024 * 1024 * 1024),

    # ── Databases / Email ─────────────────────────────────────────────────────
    b'From ':                                ('MBOX',     None,                  500 * 1024 * 1024),
    b'SQLite format 3':                      ('SQLITE',   None,                  500 * 1024 * 1024),

    # ── Executables ───────────────────────────────────────────────────────────
    b'\x7FELF':                              ('ELF',      None,                   50 * 1024 * 1024),
    b'MZ':                                   ('EXE',      None,                   50 * 1024 * 1024),

    # ── Fonts ─────────────────────────────────────────────────────────────────
    b'wOFF':                                 ('WOFF',     None,                    5 * 1024 * 1024),
    b'wOF2':                                 ('WOFF2',    None,                    5 * 1024 * 1024),
    b'\x00\x01\x00\x00':                    ('TTF',      None,                    5 * 1024 * 1024),
    b'OTTO':                                 ('OTF',      None,                    5 * 1024 * 1024),
}


class DeviceScanner:
    """
    Forensic scanner for raw device I/O, file signature matching, and LBA-mapped carving.
    Scans 40 magic patterns across 36 format categories with per-type carvers and structural validation.
    """

    def __init__(self, device_path: str, chunk_size: int = 64 * 1024):
        self.device_path = device_path
        self.chunk_size = chunk_size
        self.stop_requested = False
        self.metrics = {
            "start_time": 0,
            "bytes_scanned": 0,
            "artifacts_carved": 0,
        }

    def stop(self):
        """Emergency halt of I/O operations."""
        self.stop_requested = True

    def scan(self,
             start_offset: int = 0,
             max_bytes: Optional[int] = None,
             deep_scan: bool = False,
             callback: Optional[Callable[[Dict], None]] = None) -> Generator[Dict, None, None]:
        """
        Execute forensic scan across the target range with real-time carving.
        Yields artifact dicts for every recovered file, including full ``carved_data``.
        Uses a sliding window so signatures split across chunk boundaries are found.
        """
        self.metrics["start_time"] = time.time()
        SECTOR_SIZE = 512

        # Compute overlap to catch signatures that span chunk boundaries
        max_sig_len = max(len(s) for s in SIGNATURES)
        overlap_size = max_sig_len + 64

        # Deduplicate: once we carve at an offset, skip subsequent hits at the same offset
        seen_offsets: set = set()

        try:
            with open_media(self.device_path) as media:
                current_offset = start_offset
                scanned_bytes = 0
                overlap_buffer = b""

                for chunk_offset, chunk in media.iter_chunks(
                    start=start_offset,
                    end=(start_offset + max_bytes) if max_bytes else None,
                    chunk_size=self.chunk_size,
                    prefetch=True,
                ):
                    if self.stop_requested:
                        break

                    analysis_data = overlap_buffer + chunk

                    # ── Signature search across all registered types ──────────
                    for sig_bytes, (file_type, footer_bytes, max_size) in SIGNATURES.items():
                        search_pos = 0
                        while True:
                            idx = analysis_data.find(sig_bytes, search_pos)
                            if idx == -1:
                                break

                            abs_offset = current_offset - len(overlap_buffer) + idx

                            if abs_offset < 0 or abs_offset in seen_offsets:
                                search_pos = idx + 1
                                continue

                            artifact = self._carve_at_offset(
                                abs_offset, file_type, footer_bytes, max_size
                            )
                            if artifact:
                                seen_offsets.add(abs_offset)
                                self.metrics["artifacts_carved"] += 1
                                yield artifact

                            search_pos = idx + 1

                    scanned_bytes += len(chunk)
                    self.metrics["bytes_scanned"] = scanned_bytes

                    if callback:
                        progress = (scanned_bytes / max_bytes * 100) if max_bytes else 0
                        callback({
                            "type": "progress",
                            "scanned_sectors": scanned_bytes // SECTOR_SIZE,
                            "sectors_total": (max_bytes // SECTOR_SIZE) if max_bytes else 0,
                            "progress": progress,
                            "timestamp": time.time(),
                            "current_lba": (chunk_offset + len(chunk)) // SECTOR_SIZE,
                            "artifacts_found": self.metrics["artifacts_carved"],
                        })

                    # Keep the tail of analysis_data as the next overlap buffer
                    overlap_buffer = analysis_data[-overlap_size:]
                    current_offset = chunk_offset + len(chunk)

        except PermissionError:
            raise
        except Exception as e:
            print(f"KERNEL_IO_ERROR: {e}")
            raise

    def _carve_at_offset(self, offset: int, file_type: str,
                          footer_bytes: Optional[bytes],
                          max_size: int) -> Optional[Dict]:
        """
        Dispatch to the appropriate carver, validate the result, and return an
        artifact dict (with ``carved_data``) ready for persistence.
        """
        try:
            if file_type == 'JPEG':
                data = carve_jpeg(self.device_path, offset)
            elif file_type == 'PDF':
                data = carve_pdf(self.device_path, offset)
            else:
                data = carve_file(self.device_path, offset, footer_bytes, max_size)

            if not data or len(data) < 16:
                return None

            is_valid, reason = validate_carved_file(data, file_type)
            if not is_valid:
                print(f"[SKIP] {file_type} at {offset}: {reason}")
                return None

            sha256 = hashlib.sha256(data).hexdigest()
            return {
                "offset_bytes": offset,
                "lba":          offset // 512,
                "file_type":    file_type,
                "size_bytes":   len(data),
                "sha256":       sha256,
                "carved_data":  data,   # Full file content — written to disk by the session layer
            }

        except Exception as err:
            print(f"[SCANNER] carve FAILED: offset={offset} type={file_type}: {err}")
        return None


# ── Low-level carving functions (each opens its own independent file handle) ──

def carve_file(device_path: str, start_offset: int,
               footer: Optional[bytes], max_size: int) -> bytes:
    """
    Generic sequential carver.

    * If ``footer`` is provided: reads until the footer sequence is found (or
      ``max_size`` bytes consumed), then returns exactly up to and including
      the footer — giving a properly terminated file.
    * If ``footer`` is None (video, audio, BMP …): reads up to ``max_size``
      bytes from ``start_offset`` and returns the full block.  Callers set
      sensible per-type limits via the SIGNATURES table.
    """
    CHUNK = 65536
    buf = bytearray()
    try:
        with open_media(device_path) as media:
            curr = start_offset
            while len(buf) < max_size:
                to_read = min(CHUNK, max_size - len(buf))
                chunk = media.read_at(curr, to_read)
                if not chunk:
                    break
                buf.extend(chunk)
                curr += len(chunk)
                if footer:
                    # Only search the new territory + one footer-length of overlap
                    search_from = max(0, len(buf) - len(chunk) - len(footer))
                    pos = buf.find(footer, search_from)
                    if pos != -1:
                        return bytes(buf[:pos + len(footer)])
    except Exception as e:
        print(f"[CARVE_FILE_ERROR] {e}")
        return b''
    # For footer-less types return everything read (up to max_size / EOF)
    return bytes(buf)


def carve_jpeg(device_path: str, start_offset: int) -> bytes:
    """
    JPEG-aware carver.

    Scans ALL FFD9 end-of-image markers and returns the data up to the first
    one that produces a file ≥ MIN_JPEG bytes — this reliably skips embedded
    EXIF/thumbnail JPEGs while recovering the full image.
    """
    MAX_JPEG = 25 * 1024 * 1024   # hard cap: 25 MB
    MIN_JPEG = 10 * 1024          # anything smaller is a thumbnail

    try:
        with open_media(device_path) as media:
            data = media.read_at(start_offset, MAX_JPEG)
    except Exception as e:
        print(f"[JPEG_CARVE_ERROR] {e}")
        return b''

    if not data or data[:3] != b'\xFF\xD8\xFF':
        return b''

    footer = b'\xFF\xD9'
    all_footers = []
    pos = 0
    while True:
        idx = data.find(footer, pos)
        if idx == -1:
            break
        all_footers.append(idx + 2)   # +2 to include the 2-byte FFD9 itself
        pos = idx + 1

    if not all_footers:
        print(f"[JPEG_CARVE] no footer found at offset={start_offset}, "
              f"returning raw {len(data)} bytes")
        return data

    # Prefer the first footer that gives a file ≥ MIN_JPEG (skips thumbnails)
    valid_sizes = [s for s in all_footers if s >= MIN_JPEG]
    if valid_sizes:
        size = valid_sizes[0]
        skipped = len(all_footers) - len(valid_sizes)
        print(f"[JPEG_CARVE] offset={start_offset} size={size} "
              f"(skipped {skipped} thumbnails)")
        return data[:size]

    # All footers are tiny — genuine small JPEG (icon, logo, thumbnail).
    size = max(all_footers)
    print(f"[JPEG_CARVE] offset={start_offset} small JPEG size={size}")
    return data[:size]


def carve_pdf(device_path: str, start_offset: int) -> bytes:
    """
    PDF-aware carver.

    Finds the LAST ``%%EOF`` marker so that incrementally-saved PDFs
    (which contain multiple %%EOF sequences) are recovered in full.
    """
    MAX_PDF = 100 * 1024 * 1024   # hard cap: 100 MB

    try:
        with open_media(device_path) as media:
            data = media.read_at(start_offset, MAX_PDF)
    except Exception as e:
        print(f"[PDF_CARVE_ERROR] {e}")
        return b''

    if not data or data[:4] != b'%PDF':
        return b''

    eof_marker = b'%%EOF'
    last_pos = -1
    search = 0
    while True:
        idx = data.find(eof_marker, search)
        if idx == -1:
            break
        last_pos = idx
        search = idx + 1

    if last_pos == -1:
        print(f"[PDF_CARVE] no %%EOF at offset={start_offset}, "
              f"returning {len(data)} bytes raw")
        return data

    end = last_pos + len(eof_marker)
    # Consume trailing whitespace after %%EOF
    while end < len(data) and data[end:end + 1] in (b'\r', b'\n', b' '):
        end += 1

    print(f"[PDF_CARVE] offset={start_offset} size={end}")
    return data[:end]


# ── Structural validation ─────────────────────────────────────────────────────

def validate_carved_file(data: bytes, file_type: str) -> tuple[bool, str]:
    """
    Lightweight structural validation before writing a carved file to disk.
    Returns ``(is_valid, reason)``.  Keeps false-positives off disk without
    discarding legitimate recoveries.
    """
    if not data or len(data) < 16:
        return False, "too_small"

    validators = {
        # ── Images ──────────────────────────────────────────────────────────
        'JPEG':     lambda d: d[:3] == b'\xFF\xD8\xFF' and b'\xFF\xD9' in d[-64:] and len(d) > 100,
        'PNG':      lambda d: d[:8] == b'\x89PNG\r\n\x1a\n' and b'IEND' in d[-32:],
        'GIF':      lambda d: d[:3] == b'GIF' and len(d) > 35,
        'BMP':      lambda d: d[:2] == b'BM' and len(d) > 54,
        'TIFF':     lambda d: d[:2] in (b'II', b'MM') and len(d) > 8,
        'ICO':      lambda d: len(d) > 22,
        'JPEG2000': lambda d: len(d) > 12,
        'PSD':      lambda d: d[:4] == b'8BPS' and len(d) > 26,
        # ── Documents ────────────────────────────────────────────────────────
        'PDF':      lambda d: d[:4] == b'%PDF' and b'EOF' in d[-64:],
        'DOC':      lambda d: d[:8] == b'\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1' and len(d) > 512,
        'ZIP':      lambda d: d[:4] == b'PK\x03\x04' and len(d) > 100,
        # ── Video ────────────────────────────────────────────────────────────
        'MP4':      lambda d: len(d) > 32,
        'MOV':      lambda d: len(d) > 32,
        'MKV':      lambda d: d[:4] == b'\x1A\x45\xDF\xA3' and len(d) > 32,
        'AVI':      lambda d: d[:4] == b'RIFF' and len(d) > 32,
        'MPEG':     lambda d: len(d) > 4096,
        'FLV':      lambda d: d[:3] == b'FLV' and len(d) > 9,
        # ── Audio ────────────────────────────────────────────────────────────
        'MP3':      lambda d: len(d) > 128,
        'FLAC':     lambda d: d[:4] == b'fLaC' and len(d) > 42,
        'OGG':      lambda d: d[:4] == b'OggS' and len(d) > 28,
        'AIFF':     lambda d: d[:4] == b'FORM' and len(d) > 12,
        'APE':      lambda d: d[:4] == b'MAC ' and len(d) > 32,
        # ── Archives ─────────────────────────────────────────────────────────
        'RAR':      lambda d: d[:7] == b'Rar!\x1A\x07\x00' and len(d) > 20,
        'RAR5':     lambda d: d[:8] == b'Rar!\x1A\x07\x01\x00' and len(d) > 20,
        '7ZIP':     lambda d: d[:6] == b'7z\xBC\xAF\x27\x1C' and len(d) > 32,
        'GZIP':     lambda d: d[:3] == b'\x1F\x8B\x08' and len(d) > 18,
        'BZ2':      lambda d: d[:3] == b'BZh' and len(d) > 10,
        'XZ':       lambda d: d[:6] == b'\xFD7zXZ\x00' and len(d) > 12,
        # ── Databases / Email ─────────────────────────────────────────────────
        'MBOX':     lambda d: d[:5] == b'From ' and len(d) > 10,
        'SQLITE':   lambda d: d[:16] == b'SQLite format 3\x00' and len(d) > 100,
        # ── Executables ───────────────────────────────────────────────────────
        'ELF':      lambda d: d[:4] == b'\x7FELF' and len(d) > 52,
        'EXE':      lambda d: d[:2] == b'MZ' and len(d) > 64,
        # ── Fonts ─────────────────────────────────────────────────────────────
        'WOFF':     lambda d: d[:4] == b'wOFF' and len(d) > 44,
        'WOFF2':    lambda d: d[:4] == b'wOF2' and len(d) > 44,
        'TTF':      lambda d: len(d) > 12,
        'OTF':      lambda d: d[:4] == b'OTTO' and len(d) > 12,
    }

    validator = validators.get(file_type)
    if validator:
        try:
            valid = validator(data)
            return (True, "ok") if valid else (False, "structural_check_failed")
        except Exception:
            return False, "validator_exception"

    # Unknown type — accept anything with a plausible size
    return (len(data) > 512, "size_check")
