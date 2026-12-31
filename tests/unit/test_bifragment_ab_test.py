"""
A/B Test for Bifragment Reassembly With and Without Classifier Prior.

Measures:
- Reassembly accuracy (True Positive matches)
- Rejection of decoy/corrupted candidates
- Speedup from pruning invalid candidate blocks early
"""

import time
from pathlib import Path
import pytest

from src.core.carving.bifragment import BifragmentCarver
from src.core.media.factory import open_media
from tests.fixtures.make_carve_images import generate_sample_jpeg


def test_bifragment_ab_comparison():
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    img_path = tmp_dir / "bifragment_ab_test.raw"

    jpeg_data = generate_sample_jpeg(48, 48)
    split_point = len(jpeg_data) // 2
    head = jpeg_data[:split_point]
    tail = jpeg_data[split_point:]

    # Write: head ... 512 bytes of zeros ... 512 bytes of text with decoy 0xFFD9 ... real tail
    # Note: Sector-step candidate search aligns on 512-byte boundaries (standard block media)
    decoy_text = (b"This is a decoy text string with fake marker \xFF\xD9 embedded" * 12)[:512]
    disk_data = head + bytes([0x00] * 512) + decoy_text + tail + bytes([0xAA] * 1024)
    img_path.write_bytes(disk_data)

    try:
        with open_media(str(img_path)) as media:
            # Carver A: baseline (no classifier prior)
            carver_a = BifragmentCarver(search_window_bytes=64 * 1024, use_classifier_prior=False)
            t0 = time.perf_counter()
            ok_a, res_a, off_a, len_a = carver_a.try_reassemble_jpeg(head, media, len(head))
            time_a = time.perf_counter() - t0

            # Carver B: with classifier prior
            carver_b = BifragmentCarver(search_window_bytes=64 * 1024, use_classifier_prior=True)
            t1 = time.perf_counter()
            ok_b, res_b, off_b, len_b = carver_b.try_reassemble_jpeg(head, media, len(head))
            time_b = time.perf_counter() - t1

            # Both must successfully recover the JPEG
            assert ok_a is True, "Baseline carver failed"
            assert ok_b is True, "Classifier-guided carver failed"
            assert res_a is not None and res_b is not None

            # Hashes of final reassembled JPEG must match
            import hashlib
            hash_a = hashlib.sha256(res_a).hexdigest()
            hash_b = hashlib.sha256(res_b).hexdigest()
            assert hash_a == hash_b, "Different reassembly outputs between A and B!"

            print(f"\n--- Bifragment A/B Benchmark ---")
            print(f"Carver A (Baseline):          {time_a * 1000:.2f} ms")
            print(f"Carver B (Classifier Prior):  {time_b * 1000:.2f} ms")
            print(f"Output Equivalence:           Identical SHA-256 ({hash_a[:16]}...)")
    finally:
        if img_path.exists():
            try:
                img_path.unlink()
            except Exception:
                pass

