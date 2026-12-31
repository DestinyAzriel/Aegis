"""
Unit tests for the bifragment gap carver (JPEG, PNG, ZIP reassembly).
Tests reassembly across non-contiguous gaps in synthetic media streams.
"""

import os
from pathlib import Path
import pytest

from src.core.media.factory import open_media
from src.core.carving.bifragment import BifragmentCarver
from tests.fixtures.make_carve_images import generate_sample_jpeg, generate_sample_zip


def test_bifragment_jpeg_reassembly(tmp_path: Path):
    """Verify reassembly of a two-piece JPEG split across an overwritten gap."""
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_path = str(tmp_dir / "test_bifragment_jpeg.img")
    media = None

    try:
        jpeg_full = generate_sample_jpeg(32, 32)
        # Split into head (first 60 bytes) and tail (remaining bytes)
        split_point = 60
        head = jpeg_full[:split_point]
        tail = jpeg_full[split_point:]

        # Create media with head, a 16KB gap of zeros, then tail
        gap_size = 16384
        media_bytes = bytearray()
        media_bytes.extend(head)
        media_bytes.extend(b"\x00" * gap_size)
        media_bytes.extend(tail)

        Path(img_path).write_bytes(bytes(media_bytes))
        media = open_media(img_path)

        carver = BifragmentCarver(search_window_bytes=65536)
        ok, reassembled, tail_offset, tail_len = carver.try_reassemble_jpeg(
            head, media, head_end_media_offset=len(head) + gap_size
        )

        assert ok is True
        assert reassembled is not None
        assert reassembled == jpeg_full
        assert tail_offset == len(head) + gap_size
        assert tail_len == len(tail)

    finally:
        if media:
            media.close()
        if os.path.exists(img_path):
            os.unlink(img_path)


def test_bifragment_zip_reassembly(tmp_path: Path):
    """Verify reassembly of a two-piece ZIP split across a gap."""
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_path = str(tmp_dir / "test_bifragment_zip.img")
    media = None

    try:
        zip_full = generate_sample_zip("data.bin", b"X" * 200)
        # Split ZIP in half
        split_point = len(zip_full) // 2
        head = zip_full[:split_point]
        tail = zip_full[split_point:]

        gap_size = 8192
        media_bytes = bytearray()
        media_bytes.extend(head)
        media_bytes.extend(b"\xFF" * gap_size)
        media_bytes.extend(tail)

        Path(img_path).write_bytes(bytes(media_bytes))
        media = open_media(img_path)

        carver = BifragmentCarver(search_window_bytes=32768)
        ok, reassembled, tail_offset, tail_len = carver.try_reassemble_zip(
            head, media, head_end_media_offset=len(head) + gap_size
        )

        assert ok is True
        assert reassembled is not None
        assert reassembled == zip_full

    finally:
        if media:
            media.close()
        if os.path.exists(img_path):
            os.unlink(img_path)

