"""
Ground-truth precision and recall verification for deleted-file discovery
across NTFS and FAT32 synthetic volumes (Prompt 4 Step 0f).
"""

from __future__ import annotations

import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.media.image import RawImageMedia
from src.core.filesystems.ntfs.parser import NtfsFileSystem
from src.core.filesystems.fat.parser import FatFileSystem
from src.core.filesystems.model import NodeState
from tests.fixtures.make_fs_images import make_ntfs_volume, make_fat32_volume


def test_ntfs_deleted_file_discovery_ground_truth():
    """Verify precision and recall of deleted file discovery on NTFS synthetic fixture."""
    path, truth = make_ntfs_volume()
    try:
        media = RawImageMedia(path)
        fs = NtfsFileSystem(media)
        nodes = list(fs.walk())

        # Ground truth deleted files
        expected_deleted = {f["name"] for f in truth["files"] if f.get("state") == "DELETED"}

        # Discovered deleted files
        discovered_deleted = {n.name for n in nodes if n.state == NodeState.DELETED}

        true_positives = len(expected_deleted & discovered_deleted)
        false_positives = len(discovered_deleted - expected_deleted)
        false_negatives = len(expected_deleted - discovered_deleted)

        precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0.0
        recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0.0

        assert precision == 1.0, f"NTFS deleted file precision {precision} != 1.0 (FP: {discovered_deleted - expected_deleted})"
        assert recall == 1.0, f"NTFS deleted file recall {recall} != 1.0 (FN: {expected_deleted - discovered_deleted})"
        media.close()
    finally:
        if os.path.exists(path):
            os.unlink(path)


def test_fat32_deleted_file_discovery_ground_truth():
    """Verify precision and recall of deleted file discovery on FAT32 synthetic fixture."""
    path, truth = make_fat32_volume()
    media = None
    try:
        media = RawImageMedia(path)
        fs = FatFileSystem(media)
        nodes = list(fs.walk())

        # Ground truth deleted files
        expected_deleted = {f["name"] for f in truth["files"] if f.get("state") == "DELETED"}

        # Discovered deleted files
        discovered_deleted = {n.name for n in nodes if n.state == NodeState.DELETED}

        true_positives = len(expected_deleted & discovered_deleted)
        false_positives = len(discovered_deleted - expected_deleted)
        false_negatives = len(expected_deleted - discovered_deleted)

        precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0.0
        recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0.0

        assert precision == 1.0, f"FAT32 deleted file precision {precision} != 1.0 (FP: {discovered_deleted - expected_deleted})"
        assert recall == 1.0, f"FAT32 deleted file recall {recall} != 1.0 (FN: {expected_deleted - discovered_deleted})"
    finally:
        if media:
            media.close()
        if os.path.exists(path):
            os.unlink(path)
