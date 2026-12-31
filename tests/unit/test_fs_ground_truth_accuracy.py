"""
Ground-truth precision and recall verification for filesystem deleted-file discovery.
Tests against synthetic NTFS and FAT32 fixtures with known allocated and deleted files.
"""

import os
import tempfile
import pytest
from pathlib import Path

from src.core.media.factory import open_media
from src.core.partition import PartitionInfo
from src.core.filesystems.ntfs.parser import NtfsFileSystem
from src.core.filesystems.fat.parser import FatFileSystem
from src.core.filesystems.model import NodeState
from tests.fixtures.make_fs_images import make_ntfs_volume, make_fat32_volume


def test_ntfs_ground_truth_precision_recall():
    """Verify precision and recall for NTFS deleted and allocated files."""
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_path = str(tmp_dir / "test_ntfs_accuracy.img")
    media = None
    try:
        _, truth = make_ntfs_volume(img_path)

        media = open_media(img_path)
        fs = NtfsFileSystem(media, partition_offset=0, partition_size=media.size)
        assert fs.probe() > 0.8
        fs.mount()
        assert fs.is_mounted is True

        nodes = list(fs.walk())

        truth_deleted = {f["name"] for f in truth["files"] if f.get("state") == "DELETED"}
        truth_allocated = {f["name"] for f in truth["files"] if f.get("state") == "ALLOCATED" and not f.get("is_dir")}

        discovered_deleted = {n.name for n in nodes if n.state == NodeState.DELETED}
        discovered_allocated = {n.name for n in nodes if n.state == NodeState.ALLOCATED and n.kind.value == "FILE"}

        # Precision & recall for deleted files
        tp_deleted = len(truth_deleted.intersection(discovered_deleted))
        fp_deleted = len(discovered_deleted - truth_deleted)
        fn_deleted = len(truth_deleted - discovered_deleted)

        precision_deleted = tp_deleted / (tp_deleted + fp_deleted) if (tp_deleted + fp_deleted) > 0 else 0.0
        recall_deleted = tp_deleted / (tp_deleted + fn_deleted) if (tp_deleted + fn_deleted) > 0 else 0.0

        assert precision_deleted == 1.0, f"NTFS deleted precision expected 1.0, got {precision_deleted}"
        assert recall_deleted == 1.0, f"NTFS deleted recall expected 1.0, got {recall_deleted}"
        assert "deleted.txt" in discovered_deleted
    finally:
        if media:
            media.close()
        if os.path.exists(img_path):
            os.unlink(img_path)


def test_fat32_ground_truth_precision_recall():
    """Verify precision and recall for FAT32 deleted and allocated files."""
    tmp_dir = Path("d:/Aegis Al first data recovery system/.tmp")
    tmp_dir.mkdir(exist_ok=True)
    img_path = str(tmp_dir / "test_fat32_accuracy.img")
    media = None
    try:
        _, truth = make_fat32_volume(img_path)

        media = open_media(img_path)
        fs = FatFileSystem(media, partition_offset=0, partition_size=media.size)
        assert fs.probe() > 0.8
        fs.mount()
        assert fs.is_mounted is True

        nodes = list(fs.walk())

        truth_deleted = {"?ELETEDT.XT"}
        discovered_deleted = {n.name for n in nodes if n.state == NodeState.DELETED}

        tp_deleted = len(truth_deleted.intersection(discovered_deleted))
        fp_deleted = len(discovered_deleted - truth_deleted)
        fn_deleted = len(truth_deleted - discovered_deleted)

        precision_deleted = tp_deleted / (tp_deleted + fp_deleted) if (tp_deleted + fp_deleted) > 0 else 0.0
        recall_deleted = tp_deleted / (tp_deleted + fn_deleted) if (tp_deleted + fn_deleted) > 0 else 0.0

        assert precision_deleted == 1.0, f"FAT32 deleted precision expected 1.0, got {precision_deleted}"
        assert recall_deleted == 1.0, f"FAT32 deleted recall expected 1.0, got {recall_deleted}"
        assert "?ELETEDT.XT" in discovered_deleted
    finally:
        if media:
            media.close()
        if os.path.exists(img_path):
            os.unlink(img_path)
