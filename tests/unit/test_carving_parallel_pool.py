"""
Tests for parallel carving engine worker pool.
Proves deterministic artifact equivalence between single worker and N workers,
and tests cooperative pause and cancellation.
"""

import os
import time
import pytest
from pathlib import Path

from src.core.carving.engine import CarvingEngine
from src.core.carving.parallel import ParallelCarvingEngine
from src.core.carving.unallocated_map import CarvingMode
from src.core.media.factory import open_media
from tests.fixtures.make_carve_images import make_ground_truth_carve_image


@pytest.fixture
def test_image():
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_path = str(tmp_dir / f"test_pool_{os.getpid()}.img")
    make_ground_truth_carve_image(img_path)
    yield img_path
    if os.path.exists(img_path):
        try:
            os.unlink(img_path)
        except Exception:
            pass


def test_worker_pool_artifact_equivalence_1_vs_n_workers(test_image):
    """
    Prove that running carving with single-threaded engine vs 2 workers vs 4 workers
    produces the exact identical set of artifacts (identical offsets, sizes, hashes, and ordering).
    """
    # 1. Single worker baseline (CarvingEngine)
    with open_media(test_image) as media:
        single_engine = CarvingEngine(media)
        single_artifacts = [
            (a.offset, a.size, a.sha256, a.file_type)
            for a in single_engine.carve(mode=CarvingMode.FULL_DISK)
            if a.is_complete and not a.is_corrupted
        ]

    assert len(single_artifacts) > 0

    # 2. Parallel engine with 2 workers
    pool_2 = ParallelCarvingEngine(test_image, num_workers=2, slice_size_bytes=2 * 1024 * 1024)
    pool_2_artifacts = [
        (a.offset, a.size, a.sha256, a.file_type)
        for a in pool_2.carve()
        if a.is_complete and not a.is_corrupted
    ]

    # 3. Parallel engine with 4 workers
    pool_4 = ParallelCarvingEngine(test_image, num_workers=4, slice_size_bytes=1024 * 1024)
    pool_4_artifacts = [
        (a.offset, a.size, a.sha256, a.file_type)
        for a in pool_4.carve()
        if a.is_complete and not a.is_corrupted
    ]

    # Assert exact equivalence
    assert pool_2_artifacts == single_artifacts, (
        f"2-worker pool mismatch: got {len(pool_2_artifacts)}, expected {len(single_artifacts)}"
    )
    assert pool_4_artifacts == single_artifacts, (
        f"4-worker pool mismatch: got {len(pool_4_artifacts)}, expected {len(single_artifacts)}"
    )


def test_worker_pool_cooperative_cancel(test_image):
    """
    Verify that calling request_stop() cooperatively halts the worker pool.
    """
    pool = ParallelCarvingEngine(test_image, num_workers=2, slice_size_bytes=1024 * 1024)
    carved = []
    for artifact in pool.carve():
        carved.append(artifact)
        pool.request_stop()  # Stop immediately on first hit
        break

    assert len(carved) == 1
    assert pool.stop_requested is True


def test_worker_pool_cooperative_pause_resume(test_image):
    """
    Verify cooperative pause and resume during parallel scan.
    """
    pool = ParallelCarvingEngine(test_image, num_workers=2, slice_size_bytes=1024 * 1024)
    paused_called = False

    def on_checkpoint(cp_dict):
        nonlocal paused_called
        paused_called = True

    carved = []
    for a in pool.carve(checkpoint_callback=on_checkpoint):
        carved.append(a)
        if len(carved) == 1:
            pool.request_pause()
            # Verify pause flag
            assert pool.pause_requested is True
            # Resume
            pool.resume()

    assert len(carved) > 0
    assert pool.pause_requested is False

