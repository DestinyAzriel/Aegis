"""
Benchmark script to measure media layer read throughput and scanner performance.
Measures MB/s and peak RAM on tests/test_disk.img (50 MB).
Outputs exact measured values with system specifications.
"""

import os
import sys
import time
import tracemalloc
import platform
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.core.media.factory import open_media
from src.core.scanner import DeviceScanner

IMAGE_PATH = str(ROOT / "tests" / "test_disk.img")
FILE_SIZE = os.path.getsize(IMAGE_PATH)
FILE_SIZE_MB = FILE_SIZE / (1024 * 1024)


def benchmark_direct_reads(chunk_size=1048576, prefetch=False):
    """Benchmark sequential reading via ReadOnlyMedia."""
    tracemalloc.start()
    t0 = time.perf_counter()
    bytes_read = 0
    with open_media(IMAGE_PATH) as media:
        for offset, chunk in media.iter_chunks(chunk_size=chunk_size, prefetch=prefetch):
            bytes_read += len(chunk)
    elapsed = time.perf_counter() - t0
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    mb_s = (bytes_read / (1024 * 1024)) / elapsed
    return mb_s, elapsed, peak / (1024 * 1024)


def benchmark_scanner():
    """Benchmark full scanner carving pipeline through media layer."""
    tracemalloc.start()
    scanner = DeviceScanner(IMAGE_PATH, chunk_size=1048576)
    t0 = time.perf_counter()
    artifacts = list(scanner.scan())
    elapsed = time.perf_counter() - t0
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    mb_s = (FILE_SIZE / (1024 * 1024)) / elapsed
    return mb_s, elapsed, len(artifacts), peak / (1024 * 1024)


if __name__ == "__main__":
    print(f"Target: {IMAGE_PATH} ({FILE_SIZE_MB:.2f} MB)")
    print(f"CPU: {platform.processor()} | Cores: {os.cpu_count()} | OS: {platform.system()} {platform.release()}")

    # Warm-up run
    benchmark_direct_reads(1048576, False)

    # 1. Direct sequential read (no prefetch, 1MB chunks)
    speed_nopre, time_nopre, peak_nopre = benchmark_direct_reads(1048576, prefetch=False)
    print(f"[MediaLayer direct 1MB (prefetch=False)]: {speed_nopre:.2f} MB/s | {time_nopre:.4f}s | Peak RAM: {peak_nopre:.2f} MB")

    # 2. Prefetched read (prefetch=True, 1MB chunks)
    speed_pre, time_pre, peak_pre = benchmark_direct_reads(1048576, prefetch=True)
    print(f"[MediaLayer direct 1MB (prefetch=True)]:  {speed_pre:.2f} MB/s | {time_pre:.4f}s | Peak RAM: {peak_pre:.2f} MB")

    # 3. Full RawScanner Carving Pipeline
    speed_scan, time_scan, count, peak_scan = benchmark_scanner()
    print(f"[RawScanner with MediaLayer Carve]:       {speed_scan:.2f} MB/s | {time_scan:.4f}s | Carved: {count} | Peak RAM: {peak_scan:.2f} MB")
