"""
Generator for realistic 1 GB forensic benchmark images:
Image A: 1 GB zeros (sparse / zero-fill)
Image B: 1 GB deterministic incompressible random noise
Image C: 1 GB realistic forensic mix (~40% files, ~30% text, ~30% noise & slack)
All stored strictly in .tmp on Drive D:.
"""

import os
import struct
import zlib
import zipfile
import io
import time
from pathlib import Path
from typing import Dict, Any, List, Tuple


def create_image_a_zeros(path: str) -> None:
    """Create 1 GB sparse/zero-filled image."""
    block = b"\x00" * (1024 * 1024)  # 1 MB
    with open(path, "wb") as f:
        for _ in range(1024):
            f.write(block)


def create_image_b_noise(path: str) -> None:
    """Create 1 GB incompressible deterministic pseudo-random noise."""
    import random
    rng = random.Random(42)  # Deterministic seed
    block_64mb = rng.randbytes(64 * 1024 * 1024)
    with open(path, "wb") as f:
        for _ in range(16):
            f.write(block_64mb)


def _gen_jpeg(w: int, h: int, payload_len: int) -> bytes:
    b = bytearray()
    b.extend(b"\xFF\xD8")
    b.extend(b"\xFF\xE0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    b.extend(b"\xFF\xDB\x00\x43\x00" + b"\x10" * 64)
    b.extend(b"\xFF\xC0\x00\x0B\x08")
    b.extend(struct.pack(">HH", h, w))
    b.extend(b"\x01\x01\x11\x00")
    b.extend(b"\xFF\xDA\x00\x08\x01\x01\x00\x00\x3F\x00")
    b.extend(b"\x12\x34\x56\x78\xFF\x00\x9A\xBC" * (payload_len // 8 + 1))
    b.extend(b"\xFF\xD9")
    return bytes(b)


def _gen_png(w: int, h: int, size: int) -> bytes:
    buf = bytearray(b"\x89PNG\r\n\x1a\n")
    ihdr_data = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    ihdr_chunk = b"IHDR" + ihdr_data
    ihdr_crc = zlib.crc32(ihdr_chunk) & 0xFFFFFFFF
    buf.extend(struct.pack(">I", len(ihdr_data)) + ihdr_chunk + struct.pack(">I", ihdr_crc))

    compressed = zlib.compress(b"\x00\xAA\x55" * (size // 3 + 1))
    idat_chunk = b"IDAT" + compressed
    idat_crc = zlib.crc32(idat_chunk) & 0xFFFFFFFF
    buf.extend(struct.pack(">I", len(compressed)) + idat_chunk + struct.pack(">I", idat_crc))

    iend_chunk = b"IEND"
    iend_crc = zlib.crc32(iend_chunk) & 0xFFFFFFFF
    buf.extend(struct.pack(">I", 0) + iend_chunk + struct.pack(">I", iend_crc))
    return bytes(buf)


def _gen_pdf(page_count: int, body_size: int) -> bytes:
    buf = bytearray(f"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n".encode("ascii"))
    buf.extend(f"2 0 obj<</Type/Pages/Count {page_count}>>endobj\n".encode("ascii"))
    buf.extend(f"3 0 obj<</Length {body_size}>>stream\n".encode("ascii"))
    buf.extend(b"AegisRecover Forensic Evidence Document Corpus\n" * (body_size // 45 + 1))
    buf.extend(b"\nendstream\nendobj\n")
    xref_pos = len(buf)
    buf.extend(b"xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000052 00000 n \n0000000102 00000 n \n")
    buf.extend(f"trailer<</Size 4/Root 1 0 R>>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(buf)


def _gen_zip(num_entries: int, entry_size: int) -> bytes:
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as zf:
        for i in range(num_entries):
            zf.writestr(f"file_{i:04d}.dat", b"Forensic Payload Data Block " * (entry_size // 28 + 1))
    return bio.getvalue()


def _gen_sqlite(pages: int) -> bytes:
    buf = bytearray(pages * 4096)
    buf[:16] = b"SQLite format 3\x00"
    struct.pack_into(">H", buf, 16, 4096)
    buf[18] = 1
    buf[19] = 1
    struct.pack_into(">I", buf, 28, pages)
    return bytes(buf)


def _gen_mp4(size_bytes: int) -> bytes:
    buf = bytearray()
    # ftyp atom (32 bytes)
    ftyp_payload = b"isom\x00\x00\x02\x00isomiso2mp41"
    buf.extend(struct.pack(">I", len(ftyp_payload) + 8) + b"ftyp" + ftyp_payload)
    # moov atom (16 bytes)
    buf.extend(struct.pack(">I", 16) + b"moov" + b"\x00" * 8)
    # mdat atom taking remainder
    rem = max(16, size_bytes - len(buf))
    buf.extend(struct.pack(">I", rem) + b"mdat" + b"\x55\xAA" * ((rem - 8) // 2))
    return bytes(buf)


def create_image_c_mix(path: str) -> Dict[str, Any]:
    """
    Create 1 GB realistic mix:
    ~40% files (~410 MB) across JPEG, PNG, PDF, ZIP, SQLite, MP4
    ~30% text logs & source code (~307 MB)
    ~30% noise & unallocated slack (~307 MB)
    """
    import random
    rng = random.Random(12345)

    target_bytes = 1024 * 1024 * 1024  # 1 GB
    text_sample = ("2026-11-10 12:00:00.000 [INFO] System audit checkpoint initialized successfully.\n"
                   "kernel: [12345.678] eth0: link up, 1000Mbps, full-duplex, lpa 0xCDE1\n") * 50
    text_block = text_sample.encode("utf-8")

    manifest = {"files": [], "total_files": 0}
    written = 0

    with open(path, "wb") as f:
        # Loop generating segments until reaching 1 GB
        file_idx = 0
        while written < target_bytes:
            # 1. Write realistic file (~40% total)
            ftype = file_idx % 6
            if ftype == 0:
                fb = _gen_jpeg(640, 480, payload_len=rng.randint(20000, 200000))
                fname = "JPEG"
            elif ftype == 1:
                fb = _gen_png(256, 256, size=rng.randint(30000, 300000))
                fname = "PNG"
            elif ftype == 2:
                fb = _gen_pdf(page_count=rng.randint(1, 10), body_size=rng.randint(20000, 500000))
                fname = "PDF"
            elif ftype == 3:
                fb = _gen_zip(num_entries=rng.randint(2, 10), entry_size=rng.randint(5000, 100000))
                fname = "ZIP"
            elif ftype == 4:
                fb = _gen_sqlite(pages=rng.randint(2, 50))
                fname = "SQLITE"
            else:
                fb = _gen_mp4(size_bytes=rng.randint(200000, 1500000))
                fname = "MP4"

            f_offset = written
            f.write(fb)
            written += len(fb)
            manifest["files"].append({"type": fname, "offset": f_offset, "size": len(fb)})
            manifest["total_files"] += 1
            file_idx += 1

            if written >= target_bytes:
                break

            # 2. Write text block (~30% total)
            t_len = min(len(text_block), target_bytes - written)
            f.write(text_block[:t_len])
            written += t_len

            if written >= target_bytes:
                break

            # 3. Write noise / slack (~30% total)
            noise_len = min(rng.randint(16384, 131072), target_bytes - written)
            f.write(rng.randbytes(noise_len))
            written += noise_len

    return manifest

