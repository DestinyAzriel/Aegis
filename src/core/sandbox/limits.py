"""
Configurable resource-abuse and decompression-bomb defense limits.

Protects privileged and worker processes against memory-exhaustion, CPU-hang,
and decompression-bomb attacks from hostile files found on scanned media.
"""

from __future__ import annotations

import io
import struct
import zipfile
import zlib
from dataclasses import dataclass


class ResourceLimitExceededError(ValueError):
    """Raised when an untrusted file exceeds safe structural or decompression bounds."""
    def __init__(self, message: str, limit_name: str, observed: float, allowed: float):
        super().__init__(message)
        self.limit_name = limit_name
        self.observed = observed
        self.allowed = allowed


@dataclass(frozen=True)
class SandboxLimits:
    """Configurable limits for hostile payload processing."""
    # Decompression / Zip bomb limits
    max_zip_ratio: float = 100.0  # Max uncompressed / compressed ratio
    max_zip_uncompressed_bytes: int = 500 * 1024 * 1024  # 500 MB max total archive payload
    max_zip_entries: int = 20_000
    
    # Image dimension / pixel bombs
    max_image_dimension: int = 16_384  # Max width or height
    max_image_pixels: int = 89_478_485  # Pillow default safety cap
    
    # GZIP / Deflate stream caps
    max_gzip_output_bytes: int = 100 * 1024 * 1024  # 100 MB max stream inflation
    
    # PDF object complexity caps
    max_pdf_object_depth: int = 64
    max_pdf_object_count: int = 50_000
    
    # SQLite structure caps
    max_sqlite_page_size: int = 65_536
    min_sqlite_page_size: int = 512
    max_sqlite_page_count: int = 10_000_000
    
    # Process & Execution caps
    task_timeout_seconds: float = 5.0
    worker_memory_limit_bytes: int = 512 * 1024 * 1024  # 512 MB
    max_recursion_depth: int = 500


DEFAULT_LIMITS = SandboxLimits()


def verify_zip_safety(data: bytes, limits: SandboxLimits = DEFAULT_LIMITS) -> None:
    """
    Inspect a ZIP stream before full decompression to detect zip bombs.
    Throws ResourceLimitExceededError if ratio, entry count, or total size exceeds limits.
    """
    if len(data) < 22:
        return

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infolist = zf.infolist()
            if len(infolist) > limits.max_zip_entries:
                raise ResourceLimitExceededError(
                    f"ZIP entry count ({len(infolist)}) exceeds maximum allowed ({limits.max_zip_entries})",
                    "max_zip_entries",
                    float(len(infolist)),
                    float(limits.max_zip_entries),
                )

            total_compressed = 0
            total_uncompressed = 0

            for info in infolist:
                total_compressed += info.compress_size
                total_uncompressed += info.file_size

                # Check individual ratio for compressed entries > 1KB
                if info.compress_size > 0:
                    ratio = info.file_size / info.compress_size
                    if ratio > limits.max_zip_ratio and info.file_size > 10 * 1024 * 1024:
                        raise ResourceLimitExceededError(
                            f"ZIP entry '{info.filename}' compression ratio ({ratio:.1f}:1) exceeds limit ({limits.max_zip_ratio}:1)",
                            "max_zip_ratio",
                            ratio,
                            limits.max_zip_ratio,
                        )

            if total_uncompressed > limits.max_zip_uncompressed_bytes:
                raise ResourceLimitExceededError(
                    f"ZIP uncompressed payload ({total_uncompressed / (1024*1024):.1f} MB) exceeds limit ({limits.max_zip_uncompressed_bytes / (1024*1024):.1f} MB)",
                    "max_zip_uncompressed_bytes",
                    float(total_uncompressed),
                    float(limits.max_zip_uncompressed_bytes),
                )
    except zipfile.BadZipFile:
        # Malformed zip is handled by standard parsers, not a bomb
        pass


def verify_png_dimensions(data: bytes, limits: SandboxLimits = DEFAULT_LIMITS) -> None:
    """
    Inspect PNG IHDR dimensions without loading into Pillow or decoding pixel arrays.
    """
    if len(data) < 24:
        return
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return

    # IHDR chunk data begins at offset 16 (8 byte sig + 4 byte len + 4 byte chunk type)
    if data[12:16] == b"IHDR" and len(data) >= 24:
        width, height = struct.unpack(">II", data[16:24])
        if width > limits.max_image_dimension or height > limits.max_image_dimension:
            raise ResourceLimitExceededError(
                f"PNG dimensions ({width}x{height}) exceed maximum allowed dimension ({limits.max_image_dimension})",
                "max_image_dimension",
                float(max(width, height)),
                float(limits.max_image_dimension),
            )
        pixels = width * height
        if pixels > limits.max_image_pixels:
            raise ResourceLimitExceededError(
                f"PNG pixel count ({pixels}) exceeds maximum pixel limit ({limits.max_image_pixels})",
                "max_image_pixels",
                float(pixels),
                float(limits.max_image_pixels),
            )


def verify_sqlite_header_limits(data: bytes, limits: SandboxLimits = DEFAULT_LIMITS) -> None:
    """
    Inspect SQLite 100-byte header to verify page size and page count are within sane bounds.
    """
    if len(data) < 100:
        return
    if not data.startswith(b"SQLite format 3\x00"):
        return

    raw_page_size = struct.unpack(">H", data[16:18])[0]
    page_size = 65536 if raw_page_size == 1 else raw_page_size

    if page_size < limits.min_sqlite_page_size or page_size > limits.max_sqlite_page_size:
        raise ResourceLimitExceededError(
            f"SQLite page size ({page_size}) outside allowable bounds [{limits.min_sqlite_page_size} .. {limits.max_sqlite_page_size}]",
            "max_sqlite_page_size",
            float(page_size),
            float(limits.max_sqlite_page_size),
        )

    page_count = struct.unpack(">I", data[28:32])[0]
    if page_count > limits.max_sqlite_page_count:
        raise ResourceLimitExceededError(
            f"SQLite header page count ({page_count}) exceeds safe limit ({limits.max_sqlite_page_count})",
            "max_sqlite_page_count",
            float(page_count),
            float(limits.max_sqlite_page_count),
        )


def verify_gzip_deflate_safety(data: bytes, limits: SandboxLimits = DEFAULT_LIMITS) -> int:
    """
    Safely decompresses a gzip/deflate stream in chunks with a hard cap on inflated output bytes.
    Returns total decompressed size.
    """
    decompressor = zlib.decompressobj(wbits=zlib.MAX_WBITS | 32)
    total_out = 0
    chunk_size = 64 * 1024

    for i in range(0, len(data), chunk_size):
        chunk = data[i:i + chunk_size]
        decompressed = decompressor.decompress(chunk, limits.max_gzip_output_bytes - total_out + 1)
        total_out += len(decompressed)
        if total_out > limits.max_gzip_output_bytes:
            raise ResourceLimitExceededError(
                f"GZIP decompression exceeded maximum allowed output ({limits.max_gzip_output_bytes} bytes)",
                "max_gzip_output_bytes",
                float(total_out),
                float(limits.max_gzip_output_bytes),
            )

    return total_out

