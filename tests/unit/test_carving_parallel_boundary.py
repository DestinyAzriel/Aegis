"""
Parallel chunk boundary test.
Places file headers exactly on, one byte before, and one byte after worker chunk boundaries,
and multi-chunk files that straddle multiple worker slices; asserts identical results to single-process.
"""

import os
import hashlib
from pathlib import Path
from typing import Dict, Any, List
import pytest

from src.core.media.factory import open_media
from src.core.carving.engine import CarvingEngine
from src.core.carving.parallel import ParallelCarvingEngine
from src.core.carving.unallocated_map import CarvingMode
from tests.fixtures.make_carve_images import (
    generate_sample_jpeg,
    generate_sample_png,
    generate_sample_gif,
    generate_sample_pdf,
    generate_sample_zip,
    generate_sample_bmp,
)


def test_parallel_chunk_boundary_and_straddling_files():
    """
    Test 0e: Verify that files placed at N-1, N, N+1 of worker slice boundaries
    and files straddling across multiple chunks are carved with 100% identity
    between single-process and ParallelCarvingEngine.
    """
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_path = str(tmp_dir / f"test_boundary_{os.getpid()}.img")

    slice_size = 2 * 1024 * 1024  # 2 MB worker slice
    total_size = 12 * 1024 * 1024  # 12 MB total (6 slices)

    # Prepare sample files
    jpeg_sample = generate_sample_jpeg(32, 32)
    png_sample = generate_sample_png(24, 24)
    gif_sample = generate_sample_gif(16, 16)
    pdf_sample = generate_sample_pdf()
    zip_sample = generate_sample_zip("boundary_test.txt", b"AegisRecover Worker Boundary Content")
    # Multi-chunk large file (3.5 MB, spans across slice 2 and 3)
    large_bmp = generate_sample_bmp(1024, 800, bpp=24, fill_byte=0x77)  # ~2.4 MB

    boundary_manifest: List[Dict[str, Any]] = []

    with open(img_path, "wb") as f:
        # Fill image with noise baseline
        f.write(b"\x55\xAA\x33\xCC" * (total_size // 4))

    # Overwrite specific critical boundary locations
    with open(img_path, "r+b") as f:
        # Case 1: Header 1 byte before slice 1 boundary (slice_size - 1)
        off_before = slice_size - 1
        f.seek(off_before)
        f.write(jpeg_sample)
        boundary_manifest.append({"name": "JPEG_BEFORE", "offset": off_before, "size": len(jpeg_sample)})

        # Case 2: Header exactly on slice 2 boundary (slice_size * 2)
        off_exact = slice_size * 2
        f.seek(off_exact)
        f.write(png_sample)
        boundary_manifest.append({"name": "PNG_EXACT", "offset": off_exact, "size": len(png_sample)})

        # Case 3: Header 1 byte after slice 3 boundary (slice_size * 3 + 1)
        off_after = slice_size * 3 + 1
        f.seek(off_after)
        f.write(gif_sample)
        boundary_manifest.append({"name": "GIF_AFTER", "offset": off_after, "size": len(gif_sample)})

        # Case 4: File starting at slice 4 minus 100 bytes (splits across boundary)
        off_split = slice_size * 4 - 100
        f.seek(off_split)
        f.write(zip_sample)
        boundary_manifest.append({"name": "ZIP_SPLIT", "offset": off_split, "size": len(zip_sample)})

        # Case 5: Large file straddling across multiple slices (slice 4.5 to 5.7)
        off_straddle = int(slice_size * 4.5)
        f.seek(off_straddle)
        f.write(large_bmp)
        boundary_manifest.append({"name": "BMP_STRADDLE", "offset": off_straddle, "size": len(large_bmp)})

    try:
        # 1. Single-process baseline run
        with open_media(img_path) as media:
            single_engine = CarvingEngine(media, chunk_size=128 * 1024)
            single_artifacts = list(single_engine.carve(mode=CarvingMode.FULL_DISK))

        # 2. Worker pool run (2 workers)
        pool_2 = ParallelCarvingEngine(img_path, num_workers=2, slice_size_bytes=slice_size)
        artifacts_2 = list(pool_2.carve())

        # 3. Worker pool run (4 workers)
        pool_4 = ParallelCarvingEngine(img_path, num_workers=4, slice_size_bytes=slice_size)
        artifacts_4 = list(pool_4.carve())

        # Assert all boundary files were detected by single-process
        single_by_offset = {a.offset: a for a in single_artifacts if not a.is_corrupted}
        pool_2_by_offset = {a.offset: a for a in artifacts_2 if not a.is_corrupted}
        pool_4_by_offset = {a.offset: a for a in artifacts_4 if not a.is_corrupted}

        print("\n--- Parallel Boundary Target Check ---")
        for item in boundary_manifest:
            off = item["offset"]
            sz = item["size"]
            found_single = off in single_by_offset
            found_pool2 = off in pool_2_by_offset
            found_pool4 = off in pool_4_by_offset
            print(f"Target {item['name']:<12} at offset {off}: Single={found_single}, Pool(2)={found_pool2}, Pool(4)={found_pool4}")
            assert found_single, f"Single-process missed boundary file {item['name']} at {off}"
            assert found_pool2, f"Pool(2) missed boundary file {item['name']} at {off}"
            assert found_pool4, f"Pool(4) missed boundary file {item['name']} at {off}"

        # Assert 100% identical artifact sets between single-process and multi-worker pools
        single_tuples = sorted([(a.offset, a.size, a.file_type, a.sha256) for a in single_artifacts])
        pool2_tuples = sorted([(a.offset, a.size, a.file_type, a.sha256) for a in artifacts_2])
        pool4_tuples = sorted([(a.offset, a.size, a.file_type, a.sha256) for a in artifacts_4])

        assert pool2_tuples == single_tuples, "Discrepancy between single-process and Pool(2)!"
        assert pool4_tuples == single_tuples, "Discrepancy between single-process and Pool(4)!"
        print("Boundary equivalence: 100% identical outputs across 1, 2, and 4 workers.")

    finally:
        if os.path.exists(img_path):
            try:
                os.unlink(img_path)
            except Exception:
                pass

