"""
Declarative File Signature Registry for AegisRecover Carving Engine.
Defines format metadata, magic bytes, structural validators, ambiguity flags,
and baseline confidence scores.
"""

from dataclasses import dataclass, field
from typing import Optional, Callable, Dict, List, Any

from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia
from src.core.carving.formats import (
    validate_jpeg,
    validate_png,
    validate_gif,
    validate_bmp,
    validate_pdf,
    validate_zip,
    validate_isobmff_mp4,
    validate_riff,
    validate_sqlite,
    validate_pe,
    validate_elf,
    validate_ole2,
    validate_7z,
    validate_rar,
    validate_gzip,
    validate_mp3,
    validate_evtx,
    validate_regf,
    validate_tiff,
    validate_psd,
    validate_flac,
    validate_ogg,
    validate_rtf,
    validate_bzip2,
    validate_xz,
    validate_ebml_mkv,
    validate_ico,
)


@dataclass(frozen=True)
class FileSignature:
    """Declarative specification of a carved file signature."""
    name: str                                  # Unique identifier e.g. 'JPEG'
    extension: str                             # Normalized extension e.g. 'jpg'
    mime: str                                  # MIME type e.g. 'image/jpeg'
    category: str                              # 'Images', 'Documents', 'Archives', etc.
    magic: bytes                               # Magic header bytes
    magic_offset: int = 0                      # Offset from start of file where magic occurs
    min_header_len: int = 16                   # Minimum header length required to validate
    max_size: int = 100 * 1024 * 1024          # Upper ceiling for recovered file
    footer: Optional[bytes] = None             # Optional terminal trailer bytes
    validator: Optional[Callable[..., ValidationResult]] = None
    base_confidence: float = 0.90              # Starting confidence score
    is_ambiguous: bool = False                 # Flag for short/common magic headers (< 4 bytes)


def _generic_validator(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 100 * 1024 * 1024,
) -> ValidationResult:
    """Fallback validator for formats without deep structural parsers (low confidence)."""
    return ValidationResult(
        score=0.40,
        complete=False,
        truncated=False,
        reason="Low-confidence header match (generic fallback)",
        detected_length=min(len(header_data), max_size),
    )


# ---------------------------------------------------------------------------
# Global Registry of File Signatures
# ---------------------------------------------------------------------------

SIGNATURE_REGISTRY: List[FileSignature] = [
    # ── Images ──────────────────────────────────────────────────────────────
    FileSignature(
        name="JPEG",
        extension="jpg",
        mime="image/jpeg",
        category="Images",
        magic=b"\xFF\xD8\xFF",
        magic_offset=0,
        min_header_len=4,
        max_size=50 * 1024 * 1024,
        footer=b"\xFF\xD9",
        validator=validate_jpeg,
        base_confidence=0.95,
        is_ambiguous=False,
    ),
    FileSignature(
        name="PNG",
        extension="png",
        mime="image/png",
        category="Images",
        magic=b"\x89PNG\r\n\x1a\n",
        magic_offset=0,
        min_header_len=8,
        max_size=100 * 1024 * 1024,
        footer=b"IEND\xAE\x42\x60\x82",
        validator=validate_png,
        base_confidence=0.98,
        is_ambiguous=False,
    ),
    FileSignature(
        name="GIF87a",
        extension="gif",
        mime="image/gif",
        category="Images",
        magic=b"GIF87a",
        magic_offset=0,
        min_header_len=13,
        max_size=50 * 1024 * 1024,
        footer=b"\x3B",
        validator=validate_gif,
        base_confidence=0.95,
        is_ambiguous=False,
    ),
    FileSignature(
        name="GIF89a",
        extension="gif",
        mime="image/gif",
        category="Images",
        magic=b"GIF89a",
        magic_offset=0,
        min_header_len=13,
        max_size=50 * 1024 * 1024,
        footer=b"\x3B",
        validator=validate_gif,
        base_confidence=0.95,
        is_ambiguous=False,
    ),
    FileSignature(
        name="BMP",
        extension="bmp",
        mime="image/bmp",
        category="Images",
        magic=b"BM",
        magic_offset=0,
        min_header_len=54,
        max_size=100 * 1024 * 1024,
        validator=validate_bmp,
        base_confidence=0.50,
        is_ambiguous=True,
    ),
    FileSignature(
        name="WEBP",
        extension="webp",
        mime="image/webp",
        category="Images",
        magic=b"RIFF",
        magic_offset=0,
        min_header_len=16,
        max_size=100 * 1024 * 1024,
        validator=validate_riff,
        base_confidence=0.92,
        is_ambiguous=False,
    ),

    # ── Documents ───────────────────────────────────────────────────────────
    FileSignature(
        name="PDF",
        extension="pdf",
        mime="application/pdf",
        category="Documents",
        magic=b"%PDF-",
        magic_offset=0,
        min_header_len=8,
        max_size=200 * 1024 * 1024,
        footer=b"%%EOF",
        validator=validate_pdf,
        base_confidence=0.95,
        is_ambiguous=False,
    ),
    FileSignature(
        name="ZIP_OOXML",
        extension="zip",
        mime="application/zip",
        category="Documents",
        magic=b"PK\x03\x04",
        magic_offset=0,
        min_header_len=30,
        max_size=500 * 1024 * 1024,
        footer=b"PK\x05\x06",
        validator=validate_zip,
        base_confidence=0.96,
        is_ambiguous=False,
    ),
    FileSignature(
        name="OLE2_OFFICE",
        extension="doc",
        mime="application/msword",
        category="Documents",
        magic=b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1",
        magic_offset=0,
        min_header_len=512,
        max_size=500 * 1024 * 1024,
        validator=validate_ole2,
        base_confidence=0.94,
        is_ambiguous=False,
    ),

    # ── Audio / Video ───────────────────────────────────────────────────────
    FileSignature(
        name="MP4",
        extension="mp4",
        mime="video/mp4",
        category="Video",
        magic=b"ftyp",
        magic_offset=4,
        min_header_len=16,
        max_size=2 * 1024 * 1024 * 1024,
        validator=validate_isobmff_mp4,
        base_confidence=0.95,
        is_ambiguous=False,
    ),
    FileSignature(
        name="WAV",
        extension="wav",
        mime="audio/wav",
        category="Audio",
        magic=b"RIFF",
        magic_offset=0,
        min_header_len=44,
        max_size=1024 * 1024 * 1024,
        validator=validate_riff,
        base_confidence=0.92,
        is_ambiguous=False,
    ),
    FileSignature(
        name="AVI",
        extension="avi",
        mime="video/x-msvideo",
        category="Video",
        magic=b"RIFF",
        magic_offset=0,
        min_header_len=32,
        max_size=2 * 1024 * 1024 * 1024,
        validator=validate_riff,
        base_confidence=0.92,
        is_ambiguous=False,
    ),
    FileSignature(
        name="MP3_ID3",
        extension="mp3",
        mime="audio/mpeg",
        category="Audio",
        magic=b"ID3",
        magic_offset=0,
        min_header_len=10,
        max_size=50 * 1024 * 1024,
        validator=validate_mp3,
        base_confidence=0.90,
        is_ambiguous=False,
    ),

    # ── Archives ────────────────────────────────────────────────────────────
    FileSignature(
        name="7ZIP",
        extension="7z",
        mime="application/x-7z-compressed",
        category="Archives",
        magic=b"7z\xBC\xAF\x27\x1C",
        magic_offset=0,
        min_header_len=32,
        max_size=1024 * 1024 * 1024,
        validator=validate_7z,
        base_confidence=0.98,
        is_ambiguous=False,
    ),
    FileSignature(
        name="RAR",
        extension="rar",
        mime="application/x-rar-compressed",
        category="Archives",
        magic=b"Rar!\x1A\x07",
        magic_offset=0,
        min_header_len=7,
        max_size=1024 * 1024 * 1024,
        validator=validate_rar,
        base_confidence=0.95,
        is_ambiguous=False,
    ),
    FileSignature(
        name="GZIP",
        extension="gz",
        mime="application/gzip",
        category="Archives",
        magic=b"\x1F\x8B\x08",
        magic_offset=0,
        min_header_len=10,
        max_size=500 * 1024 * 1024,
        validator=validate_gzip,
        base_confidence=0.90,
        is_ambiguous=False,
    ),

    # ── Databases ───────────────────────────────────────────────────────────
    FileSignature(
        name="SQLITE",
        extension="sqlite",
        mime="application/x-sqlite3",
        category="Databases",
        magic=b"SQLite format 3\x00",
        magic_offset=0,
        min_header_len=100,
        max_size=10 * 1024 * 1024 * 1024,
        validator=validate_sqlite,
        base_confidence=0.98,
        is_ambiguous=False,
    ),

    # ── Executables ─────────────────────────────────────────────────────────
    FileSignature(
        name="PE_EXE",
        extension="exe",
        mime="application/x-dosexec",
        category="Executables",
        magic=b"MZ",
        magic_offset=0,
        min_header_len=64,
        max_size=500 * 1024 * 1024,
        validator=validate_pe,
        base_confidence=0.50,
        is_ambiguous=True,
    ),
    FileSignature(
        name="ELF",
        extension="elf",
        mime="application/x-executable",
        category="Executables",
        magic=b"\x7FELF",
        magic_offset=0,
        min_header_len=52,
        max_size=500 * 1024 * 1024,
        validator=validate_elf,
        base_confidence=0.95,
        is_ambiguous=False,
    ),

    # ── System Logs & Forensics ─────────────────────────────────────────────
    FileSignature(
        name="EVTX",
        extension="evtx",
        mime="application/x-ms-evtx",
        category="System Logs",
        magic=b"ElfFile\x00",
        magic_offset=0,
        min_header_len=128,
        max_size=1024 * 1024 * 1024,
        validator=validate_evtx,
        base_confidence=0.98,
        is_ambiguous=False,
    ),
    FileSignature(
        name="REGF",
        extension="dat",
        mime="application/x-ms-regf",
        category="System Logs",
        magic=b"regf",
        magic_offset=0,
        min_header_len=512,
        max_size=500 * 1024 * 1024,
        validator=validate_regf,
        base_confidence=0.98,
        is_ambiguous=False,
    ),

    # ── Extended Formats (RAW/TIFF, Creative, Lossless Audio, Modern Video & Archives) ──
    FileSignature(
        name="TIFF_LE",
        extension="tif",
        mime="image/tiff",
        category="Images",
        magic=b"II\x2A\x00",
        magic_offset=0,
        min_header_len=8,
        max_size=250 * 1024 * 1024,
        validator=validate_tiff,
        base_confidence=0.92,
        is_ambiguous=False,
    ),
    FileSignature(
        name="TIFF_BE",
        extension="tif",
        mime="image/tiff",
        category="Images",
        magic=b"MM\x00\x2A",
        magic_offset=0,
        min_header_len=8,
        max_size=250 * 1024 * 1024,
        validator=validate_tiff,
        base_confidence=0.92,
        is_ambiguous=False,
    ),
    FileSignature(
        name="PSD",
        extension="psd",
        mime="image/vnd.adobe.photoshop",
        category="Images",
        magic=b"8BPS",
        magic_offset=0,
        min_header_len=26,
        max_size=500 * 1024 * 1024,
        validator=validate_psd,
        base_confidence=0.92,
        is_ambiguous=False,
    ),
    FileSignature(
        name="ICO",
        extension="ico",
        mime="image/x-icon",
        category="Images",
        magic=b"\x00\x00\x01\x00",
        magic_offset=0,
        min_header_len=22,
        max_size=16 * 1024 * 1024,
        validator=validate_ico,
        base_confidence=0.80,
        is_ambiguous=True,
    ),
    FileSignature(
        name="FLAC",
        extension="flac",
        mime="audio/flac",
        category="Audio",
        magic=b"fLaC",
        magic_offset=0,
        min_header_len=42,
        max_size=200 * 1024 * 1024,
        validator=validate_flac,
        base_confidence=0.94,
        is_ambiguous=False,
    ),
    FileSignature(
        name="OGG",
        extension="ogg",
        mime="audio/ogg",
        category="Audio",
        magic=b"OggS",
        magic_offset=0,
        min_header_len=27,
        max_size=200 * 1024 * 1024,
        validator=validate_ogg,
        base_confidence=0.93,
        is_ambiguous=False,
    ),
    FileSignature(
        name="MKV_WEBM",
        extension="mkv",
        mime="video/x-matroska",
        category="Video",
        magic=b"\x1A\x45\xDF\xA3",
        magic_offset=0,
        min_header_len=16,
        max_size=2 * 1024 * 1024 * 1024,
        validator=validate_ebml_mkv,
        base_confidence=0.90,
        is_ambiguous=False,
    ),
    FileSignature(
        name="RTF",
        extension="rtf",
        mime="application/rtf",
        category="Documents",
        magic=b"{\\rtf",
        magic_offset=0,
        min_header_len=12,
        max_size=50 * 1024 * 1024,
        validator=validate_rtf,
        base_confidence=0.92,
        is_ambiguous=False,
    ),
    FileSignature(
        name="BZIP2",
        extension="bz2",
        mime="application/x-bzip2",
        category="Archives",
        magic=b"BZh",
        magic_offset=0,
        min_header_len=10,
        max_size=500 * 1024 * 1024,
        validator=validate_bzip2,
        base_confidence=0.88,
        is_ambiguous=True,
    ),
    FileSignature(
        name="XZ",
        extension="xz",
        mime="application/x-xz",
        category="Archives",
        magic=b"\xFD7zXZ\x00",
        magic_offset=0,
        min_header_len=12,
        max_size=500 * 1024 * 1024,
        validator=validate_xz,
        base_confidence=0.95,
        is_ambiguous=False,
    ),
]


def get_signature_by_name(name: str) -> Optional[FileSignature]:
    """Retrieve a signature entry by its name."""
    for sig in SIGNATURE_REGISTRY:
        if sig.name == name:
            return sig
    return None


def get_all_signatures() -> List[FileSignature]:
    """Return all registered file signatures."""
    return list(SIGNATURE_REGISTRY)

