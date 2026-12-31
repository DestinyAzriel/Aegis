"""
Real-scale benchmark: 1,000,000 MFT records and large-scale SQLite indexing.
Evaluates nodes/sec, peak RAM, and database file size.
"""

import os
import sys
import time
import tempfile
import psutil
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.filesystems.index import FileSystemIndex
from src.core.filesystems.model import (
    FsNode,
    NodeKind,
    NodeState,
    Recoverability,
    FsTimestamps,
    DataRun,
)


def run_scale_benchmark(target_nodes: int = 1_000_000, batch_size: int = 25_000):
    process = psutil.Process()
    print("=" * 65)
    print(f"AegisRecover Real-Scale Benchmark: {target_nodes:,} Nodes")
    print(f"Platform: {sys.platform} | Batch size: {batch_size:,}")
    print("=" * 65)

    tmp_dir = Path(__file__).resolve().parent.parent.parent / ".tmp"
    tmp_dir.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".db", dir=str(tmp_dir), delete=False) as db_f:
        db_path = db_f.name

    idx = FileSystemIndex(db_path)
    idx.begin_bulk_load()

    start_ram = process.memory_info().rss
    t0 = time.perf_counter()

    ts = FsTimestamps(created="2026-11-10T00:00:00Z", modified="2026-11-10T00:00:00Z")
    runs = [DataRun(start_byte=4096, length_bytes=4096)]

    inserted = 0
    pure_index_time = 0.0

    while inserted < target_nodes:
        # Generate batch
        nodes_batch = [
            FsNode(
                node_id=f"rec{i}",
                parent_id="rec5",
                name=f"file_{i:07d}.dat",
                full_path=f"/dir/file_{i:07d}.dat",
                kind=NodeKind.FILE,
                state=NodeState.ALLOCATED,
                size_bytes=4096,
                timestamps=ts,
                data_runs=runs,
                fs_type="NTFS",
                source_record_id=i,
            )
            for i in range(inserted, min(inserted + batch_size, target_nodes))
        ]
        t_ins0 = time.perf_counter()
        idx.insert_nodes_batch(nodes_batch, fast_bulk=True)
        t_ins1 = time.perf_counter()
        pure_index_time += (t_ins1 - t_ins0)
        inserted += len(nodes_batch)

    t1 = time.perf_counter()
    end_ram = process.memory_info().rss

    t_post0 = time.perf_counter()
    idx.end_bulk_load()
    t_post1 = time.perf_counter()
    post_index_time = t_post1 - t_post0
    idx.close()

    total_duration = t1 - t0 + post_index_time
    total_rate = target_nodes / total_duration if total_duration > 0 else 0
    index_only_rate = target_nodes / pure_index_time if pure_index_time > 0 else 0
    db_size_mb = os.path.getsize(db_path) / (1024 * 1024)
    ram_mb = (end_ram - start_ram) / (1024 * 1024)

    print(f"Ingested {target_nodes:,} nodes:")
    print(f" - Pure SQLite Ingestion: {pure_index_time:.2f} s ({index_only_rate:,.0f} nodes/sec)")
    print(f" - Post-load Index & FTS Build: {post_index_time:.2f} s")
    print(f" - End-to-end Total: {total_duration:.2f} s ({total_rate:,.0f} nodes/sec)")
    print(f"Database Size: {db_size_mb:.2f} MB")
    print(f"Peak RAM Delta: {ram_mb:.2f} MB")
    print("=" * 65)
    print(f"Database Size: {db_size_mb:.2f} MB")
    print(f"Peak RAM Delta: {ram_mb:.2f} MB")
    print("=" * 65)

    os.unlink(db_path)
    wal_path = db_path + "-wal"
    if os.path.exists(wal_path):
        os.unlink(wal_path)
    shm_path = db_path + "-shm"
    if os.path.exists(shm_path):
        os.unlink(shm_path)

    return {
        "nodes": target_nodes,
        "seconds": total_duration,
        "pure_index_time": pure_index_time,
        "pure_index_rate": index_only_rate,
        "post_index_time": post_index_time,
        "rate": total_rate,
        "db_size_mb": db_size_mb,
        "ram_mb": ram_mb,
    }


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    run_scale_benchmark(count)

