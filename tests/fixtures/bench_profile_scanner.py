"""
Profile the current carving scan on a 1 GB synthetic disk image using cProfile.
Identifies execution bottlenecks and records stats for docs/BENCHMARKS.md.
"""

import cProfile
import io
import os
import pstats
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.scanner import DeviceScanner


def create_1gb_sparse_image(path: str) -> None:
    """Create a 1 GB image with sparse regions and interspersed valid files and noise."""
    target_size = 1024 * 1024 * 1024  # 1 GB
    chunk_pattern = b"\x00" * 32768 + b"\xAA" * 16384 + b"\x55" * 16384

    # Embed a few realistic files at various offsets
    jpeg_sample = (
        b"\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        + b"\xFF\xDB\x00\x43\x00" + b"\x01" * 64
        + b"\xFF\xC0\x00\x0B\x08\x00\x40\x00\x40\x01\x01\x11\x00"
        + b"\xFF\xDA\x00\x08\x01\x01\x00\x00\x3F\x00\xAA\xBB\xCC"
        + b"\xFF\xD9"
    )

    pdf_sample = (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"xref\n0 2\n0000000000 65535 f \n0000000009 00000 n \n"
        b"trailer<</Size 2/Root 1 0 R>>\nstartxref\n50\n%%EOF\n"
    )

    with open(path, "wb") as f:
        # Write first 50MB with patterned data and sample files
        written = 0
        while written < 100 * 1024 * 1024:
            f.write(chunk_pattern)
            written += len(chunk_pattern)
            if written == 10 * 1024 * 1024:
                f.write(jpeg_sample)
                written += len(jpeg_sample)
            elif written == 30 * 1024 * 1024:
                f.write(pdf_sample)
                written += len(pdf_sample)

        # Seek to 1GB - 64KB and write end marker to make it a 1GB sparse file on NTFS
        f.seek(target_size - 65536)
        f.write(b"\x00" * 65536)


def run_profile(img_path: str, scan_bytes: int = 100 * 1024 * 1024) -> str:
    """Run cProfile on DeviceScanner across scan_bytes."""
    scanner = DeviceScanner(img_path, chunk_size=64 * 1024)

    pr = cProfile.Profile()
    t0 = time.perf_counter()
    pr.enable()

    count = 0
    for artifact in scanner.scan(start_offset=0, max_bytes=scan_bytes):
        count += 1

    pr.disable()
    t1 = time.perf_counter()

    duration = t1 - t0
    rate_mbs = (scan_bytes / (1024 * 1024)) / duration if duration > 0 else 0

    s = io.StringIO()
    ps = pstats.Stats(pr, stream=s).sort_stats(pstats.SortKey.CUMULATIVE)
    ps.print_stats(25)

    header = (
        "=" * 70 + "\n"
        f"AegisRecover Scanner cProfile: {scan_bytes / (1024*1024):.0f} MB scanned in {duration:.2f} s\n"
        f"Throughput: {rate_mbs:.2f} MB/s | Artifacts Found: {count}\n"
        + "=" * 70 + "\n"
    )
    return header + s.getvalue()


if __name__ == "__main__":
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_file = str(tmp_dir / "bench_profile_1gb.img")
    try:
        print("Generating 1 GB sparse disk image on Drive D...")
        create_1gb_sparse_image(img_file)
        print("Running cProfile scan...")
        report = run_profile(img_file, scan_bytes=100 * 1024 * 1024)
        print(report)
    finally:
        if os.path.exists(img_file):
            os.unlink(img_file)

