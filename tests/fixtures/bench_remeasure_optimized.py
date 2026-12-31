"""
Re-measurement benchmark for optimized carving engine across Image B and Image C.
Runs as a top-level script for safe Windows multiprocessing.
"""

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.media.factory import open_media
from src.core.carving.matcher import MultiPatternMatcher
from src.core.carving.engine import CarvingEngine
from src.core.carving.parallel import ParallelCarvingEngine
from src.core.carving.unallocated_map import CarvingMode
from tests.fixtures.make_1gb_benchmark_images import create_image_b_noise, create_image_c_mix


def run_benchmark():
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_b = str(tmp_dir / "bench_remeasure_b_noise.img")
    img_c = str(tmp_dir / "bench_remeasure_c_mix.img")

    print("=" * 60)
    print("AegisRecover Post-Optimization Carving Benchmark")
    print("=" * 60)

    try:
        # 1. Image B (Noise)
        print(">>> Generating 1 GB Image B (Noise)...", flush=True)
        create_image_b_noise(img_b)

        print("Testing Matcher on Image B...", flush=True)
        matcher = MultiPatternMatcher()
        t0 = time.perf_counter()
        hits_b = 0
        with open_media(img_b) as media:
            for off, chunk in media.iter_chunks(chunk_size=128 * 1024):
                hits_b += len(list(matcher.match_chunk(chunk, off)))
        t1 = time.perf_counter()
        rate_b_matcher = 1024 / (t1 - t0)
        print(f"Image B Matcher: {rate_b_matcher:.2f} MB/s ({hits_b} hits in {t1-t0:.2f}s)", flush=True)

        print("Testing Single Carve on Image B...", flush=True)
        t0 = time.perf_counter()
        art_b = 0
        with open_media(img_b) as media:
            engine = CarvingEngine(media, chunk_size=128 * 1024)
            for a in engine.carve(mode=CarvingMode.FULL_DISK):
                art_b += 1
        t1 = time.perf_counter()
        rate_b_single = 1024 / (t1 - t0)
        print(f"Image B Single Carve: {rate_b_single:.2f} MB/s ({art_b} artifacts in {t1-t0:.2f}s)", flush=True)

        print("Testing Parallel Pool(4) on Image B...", flush=True)
        t0 = time.perf_counter()
        art_b_pool = 0
        pool_b = ParallelCarvingEngine(img_b, num_workers=4, slice_size_bytes=8 * 1024 * 1024)
        for a in pool_b.carve():
            art_b_pool += 1
        t1 = time.perf_counter()
        rate_b_pool = 1024 / (t1 - t0)
        print(f"Image B Pool(4) Carve: {rate_b_pool:.2f} MB/s ({art_b_pool} artifacts in {t1-t0:.2f}s)", flush=True)

        os.unlink(img_b)

        # 2. Image C (Mix)
        print("\n>>> Generating 1 GB Image C (Realistic Mix)...", flush=True)
        manifest_c = create_image_c_mix(img_c)

        print(f"Testing Matcher on Image C ({manifest_c['total_files']} files)...", flush=True)
        t0 = time.perf_counter()
        hits_c = 0
        with open_media(img_c) as media:
            for off, chunk in media.iter_chunks(chunk_size=128 * 1024):
                hits_c += len(list(matcher.match_chunk(chunk, off)))
        t1 = time.perf_counter()
        rate_c_matcher = 1024 / (t1 - t0)
        print(f"Image C Matcher: {rate_c_matcher:.2f} MB/s ({hits_c} hits in {t1-t0:.2f}s)", flush=True)

        print("Testing Single Carve on Image C...", flush=True)
        t0 = time.perf_counter()
        art_c = 0
        with open_media(img_c) as media:
            engine = CarvingEngine(media, chunk_size=128 * 1024)
            for a in engine.carve(mode=CarvingMode.FULL_DISK):
                art_c += 1
        t1 = time.perf_counter()
        rate_c_single = 1024 / (t1 - t0)
        print(f"Image C Single Carve: {rate_c_single:.2f} MB/s ({art_c} artifacts in {t1-t0:.2f}s)", flush=True)

        print("Testing Parallel Pool(4) on Image C...", flush=True)
        t0 = time.perf_counter()
        art_c_pool = 0
        pool_c = ParallelCarvingEngine(img_c, num_workers=4, slice_size_bytes=8 * 1024 * 1024)
        for a in pool_c.carve():
            art_c_pool += 1
        t1 = time.perf_counter()
        rate_c_pool = 1024 / (t1 - t0)
        print(f"Image C Pool(4) Carve: {rate_c_pool:.2f} MB/s ({art_c_pool} artifacts in {t1-t0:.2f}s)", flush=True)

        os.unlink(img_c)

    except Exception as e:
        print(f"Error during benchmark: {e}", flush=True)
        import traceback
        traceback.print_exc()
        for p in (img_b, img_c):
            if os.path.exists(p):
                os.unlink(p)


if __name__ == "__main__":
    run_benchmark()

