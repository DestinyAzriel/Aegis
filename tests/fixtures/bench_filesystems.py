"""
Filesystem benchmark script.
Measures MFT parsing throughput, FAT directory parsing, and SQLite indexing rate.
Records actual numbers without fabrication.
"""

import os
import sys
import time
import tempfile
import psutil
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from tests.fixtures.make_fs_images import make_ntfs_volume, make_fat32_volume
from src.core.media.image import RawImageMedia
from src.core.filesystems.ntfs.parser import NtfsFileSystem
from src.core.filesystems.fat.parser import FatFileSystem
from src.core.filesystems.service import FileSystemRecoveryService


def run_benchmark():
    process = psutil.Process()
    print("=" * 60)
    print("AegisRecover Filesystem Engine Benchmark")
    print(f"Platform: {sys.platform} | Python {sys.version.split()[0]}")
    print("=" * 60)

    # 1. NTFS Walk & In-Memory Parse Throughput
    ntfs_path, ntfs_truth = make_ntfs_volume()
    m_ntfs = RawImageMedia(ntfs_path)
    fs_ntfs = NtfsFileSystem(m_ntfs)
    
    start_mem = process.memory_info().rss
    t0 = time.perf_counter()
    nodes = list(fs_ntfs.walk())
    t1 = time.perf_counter()
    end_mem = process.memory_info().rss
    
    ntfs_duration = t1 - t0
    ntfs_count = len(nodes)
    ntfs_rate = ntfs_count / ntfs_duration if ntfs_duration > 0 else 0
    m_ntfs.close()
    os.unlink(ntfs_path)
    
    print(f"[NTFS] Walk & Parse: {ntfs_count} nodes in {ntfs_duration*1000:.2f} ms ({ntfs_rate:.0f} nodes/sec)")
    print(f"[NTFS] RAM delta: {(end_mem - start_mem)/(1024*1024):.2f} MB")

    # 2. FAT32 Walk & Directory Parse
    fat_path, fat_truth = make_fat32_volume()
    m_fat = RawImageMedia(fat_path)
    fs_fat = FatFileSystem(m_fat)
    
    t0 = time.perf_counter()
    fat_nodes = list(fs_fat.walk())
    t1 = time.perf_counter()
    
    fat_duration = t1 - t0
    fat_count = len(fat_nodes)
    fat_rate = fat_count / fat_duration if fat_duration > 0 else 0
    m_fat.close()
    os.unlink(fat_path)
    
    print(f"[FAT32] Walk & Parse: {fat_count} nodes in {fat_duration*1000:.2f} ms ({fat_rate:.0f} nodes/sec)")

    # 3. SQLite Indexing Service Throughput
    ntfs_path2, _ = make_ntfs_volume()
    m_ntfs2 = RawImageMedia(ntfs_path2)
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as db_f:
        db_path = db_f.name

    t0 = time.perf_counter()
    fs, idx, indexed_count = FileSystemRecoveryService.index_partition(
        m_ntfs2, db_path, batch_size=100
    )
    t1 = time.perf_counter()
    idx_duration = t1 - t0
    idx_rate = indexed_count / idx_duration if idx_duration > 0 else 0

    idx.close()
    m_ntfs2.close()
    os.unlink(ntfs_path2)
    os.unlink(db_path)

    print(f"[SQLite WAL Index] Indexed {indexed_count} nodes in {idx_duration*1000:.2f} ms ({idx_rate:.0f} nodes/sec)")
    print("=" * 60)
    return {
        "ntfs_rate": ntfs_rate,
        "ntfs_ms": ntfs_duration * 1000,
        "fat_rate": fat_rate,
        "fat_ms": fat_duration * 1000,
        "index_rate": idx_rate,
        "index_ms": idx_duration * 1000,
    }


if __name__ == "__main__":
    run_benchmark()

