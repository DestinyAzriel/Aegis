"""
Benchmark suite runner measuring matcher, single-process, and worker pool carving
across Image A (Zeros), Image B (Noise), and Image C (Realistic Mix).
Records empirical MB/s, candidate counts, peak RAM, and CPU time for docs/BENCHMARKS.md.
"""

import os
import sys
import time
import cProfile
import pstats
import io
import psutil
from pathlib import Path
from typing import Dict, Any, List

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.media.factory import open_media
from src.core.carving.matcher import MultiPatternMatcher
from src.core.carving.engine import CarvingEngine
from src.core.carving.parallel import ParallelCarvingEngine
from src.core.carving.unallocated_map import CarvingMode
from tests.fixtures.make_1gb_benchmark_images import (
    create_image_a_zeros,
    create_image_b_noise,
    create_image_c_mix,
)


def bench_matcher_only(image_path: str, chunk_size: int = 64 * 1024) -> Dict[str, Any]:
    """Measure raw matcher throughput without carving or validation."""
    matcher = MultiPatternMatcher()
    proc = psutil.Process()
    ram_start = proc.memory_info().rss
    t_cpu_start = time.process_time()
    t_wall_start = time.perf_counter()

    total_bytes = 0
    candidate_hits = 0

    with open_media(image_path) as media:
        total_bytes = media.size
        for chunk_offset, chunk in media.iter_chunks(chunk_size=chunk_size, prefetch=True):
            hits = list(matcher.match_chunk(chunk, chunk_offset))
            candidate_hits += len(hits)

    t_wall_end = time.perf_counter()
    t_cpu_end = time.process_time()
    ram_end = proc.memory_info().rss

    duration = t_wall_end - t_wall_start
    cpu_time = t_cpu_end - t_cpu_start
    rate_mbs = (total_bytes / (1024 * 1024)) / duration if duration > 0 else 0
    ram_mb = (ram_end - ram_start) / (1024 * 1024)

    return {
        "rate_mbs": round(rate_mbs, 2),
        "duration": round(duration, 3),
        "cpu_time": round(cpu_time, 3),
        "candidate_hits": candidate_hits,
        "ram_mb": round(ram_mb, 2),
    }


def bench_single_carve(image_path: str, chunk_size: int = 64 * 1024) -> Dict[str, Any]:
    """Measure single-process full scan throughput (matching + validation + sha256)."""
    proc = psutil.Process()
    ram_start = proc.memory_info().rss
    t_cpu_start = time.process_time()
    t_wall_start = time.perf_counter()

    artifacts_count = 0
    total_bytes = 0

    with open_media(image_path) as media:
        total_bytes = media.size
        engine = CarvingEngine(media, chunk_size=chunk_size)
        for artifact in engine.carve(mode=CarvingMode.FULL_DISK):
            artifacts_count += 1

    t_wall_end = time.perf_counter()
    t_cpu_end = time.process_time()
    ram_end = proc.memory_info().rss

    duration = t_wall_end - t_wall_start
    cpu_time = t_cpu_end - t_cpu_start
    rate_mbs = (total_bytes / (1024 * 1024)) / duration if duration > 0 else 0
    ram_mb = (ram_end - ram_start) / (1024 * 1024)

    return {
        "rate_mbs": round(rate_mbs, 2),
        "duration": round(duration, 3),
        "cpu_time": round(cpu_time, 3),
        "artifacts_found": artifacts_count,
        "ram_mb": round(ram_mb, 2),
    }


def bench_parallel_carve(image_path: str, num_workers: int = 4) -> Dict[str, Any]:
    """Measure worker pool full scan throughput."""
    proc = psutil.Process()
    ram_start = proc.memory_info().rss
    t_wall_start = time.perf_counter()

    artifacts_count = 0
    with open_media(image_path) as media:
        total_bytes = media.size

    engine = ParallelCarvingEngine(image_path, num_workers=num_workers)
    for artifact in engine.carve():
        artifacts_count += 1

    t_wall_end = time.perf_counter()
    ram_end = proc.memory_info().rss

    duration = t_wall_end - t_wall_start
    rate_mbs = (total_bytes / (1024 * 1024)) / duration if duration > 0 else 0
    ram_mb = (ram_end - ram_start) / (1024 * 1024)

    return {
        "rate_mbs": round(rate_mbs, 2),
        "duration": round(duration, 3),
        "artifacts_found": artifacts_count,
        "ram_mb": round(ram_mb, 2),
    }


def profile_image_c(image_path: str) -> str:
    """Profile full carve on Image C using cProfile and return top hotspots."""
    pr = cProfile.Profile()
    with open_media(image_path) as media:
        engine = CarvingEngine(media)
        pr.enable()
        count = 0
        for _ in engine.carve(mode=CarvingMode.FULL_DISK):
            count += 1
        pr.disable()

    s = io.StringIO()
    ps = pstats.Stats(pr, stream=s).sort_stats(pstats.SortKey.CUMULATIVE)
    ps.print_stats(15)
    return s.getvalue()


if __name__ == "__main__":
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)

    img_a = str(tmp_dir / "bench_1gb_image_a_zeros.img")
    img_b = str(tmp_dir / "bench_1gb_image_b_noise.img")
    img_c = str(tmp_dir / "bench_1gb_image_c_mix.img")

    try:
        # ── Image A: Zeros ──
        print(">>> Generating Image A (Zeros)...")
        create_image_a_zeros(img_a)
        print("Benchmarking Image A...")
        res_a_match = bench_matcher_only(img_a)
        res_a_single = bench_single_carve(img_a)
        res_a_pool = bench_parallel_carve(img_a, num_workers=4)
        print(f"Image A - Matcher: {res_a_match['rate_mbs']} MB/s, Single: {res_a_single['rate_mbs']} MB/s, Pool(4): {res_a_pool['rate_mbs']} MB/s")
        os.unlink(img_a)

        # ── Image B: Random Noise ──
        print(">>> Generating Image B (Noise)...")
        create_image_b_noise(img_b)
        print("Benchmarking Image B...")
        res_b_match = bench_matcher_only(img_b)
        res_b_single = bench_single_carve(img_b)
        res_b_pool = bench_parallel_carve(img_b, num_workers=4)
        print(f"Image B - Matcher: {res_b_match['rate_mbs']} MB/s, Single: {res_b_single['rate_mbs']} MB/s, Pool(4): {res_b_pool['rate_mbs']} MB/s")
        os.unlink(img_b)

        # ── Image C: Realistic Mix ──
        print(">>> Generating Image C (Mix)...")
        manifest_c = create_image_c_mix(img_c)
        print(f"Benchmarking Image C (manifest files={manifest_c['total_files']})...")
        res_c_match = bench_matcher_only(img_c)
        res_c_single = bench_single_carve(img_c)
        res_c_pool = bench_parallel_carve(img_c, num_workers=4)
        print(f"Image C - Matcher: {res_c_match['rate_mbs']} MB/s, Single: {res_c_single['rate_mbs']} MB/s, Pool(4): {res_c_pool['rate_mbs']} MB/s")

        print("Profiling Image C hotspots...")
        prof_report = profile_image_c(img_c)
        print(prof_report[:1200])

        os.unlink(img_c)

    except Exception as e:
        print(f"Benchmark error: {e}")
        import traceback
        traceback.print_exc()
        for p in (img_a, img_b, img_c):
            if os.path.exists(p):
                os.unlink(p)

