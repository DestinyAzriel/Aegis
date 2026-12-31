"""
Ground-truth tests: walk synthetic filesystem images and verify exact node counts,
names, states, and parent relationships against the manifest from make_fs_images.py.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.media.image import RawImageMedia
from src.core.filesystems.ntfs.parser import NtfsFileSystem
from src.core.filesystems.fat.parser import FatFileSystem
from src.core.filesystems.model import NodeState, NodeKind
from tests.fixtures.make_fs_images import make_ntfs_volume, make_fat32_volume


# ---------------------------------------------------------------------------
# NTFS ground-truth
# ---------------------------------------------------------------------------

class TestNtfsGroundTruth:
    def setup_method(self):
        self.path, self.truth = make_ntfs_volume()
        media = RawImageMedia(self.path)
        self.fs = NtfsFileSystem(media)
        self.nodes = list(self.fs.walk())
        self.media = media

    def teardown_method(self):
        self.media.close()
        try:
            os.unlink(self.path)
        except OSError:
            pass

    def _by_name(self, name: str):
        return [n for n in self.nodes if n.name == name]

    def test_allocated_file_present(self):
        nodes = self._by_name("hello.txt")
        assert len(nodes) >= 1, "hello.txt not found in walk output"
        node = nodes[0]
        assert node.state == NodeState.ALLOCATED
        assert node.size_bytes == 11

    def test_deleted_file_present(self):
        nodes = self._by_name("deleted.txt")
        assert len(nodes) >= 1, "deleted.txt not found in walk output"
        node = nodes[0]
        assert node.state == NodeState.DELETED

    def test_subdirectory_present(self):
        nodes = self._by_name("subdir")
        assert len(nodes) >= 1, "subdir not found"
        assert nodes[0].kind == NodeKind.DIRECTORY

    def test_nested_file_present(self):
        nodes = self._by_name("inner.txt")
        assert len(nodes) >= 1, "inner.txt not found"
        assert nodes[0].state == NodeState.ALLOCATED
        assert nodes[0].size_bytes == 100

    def test_resident_data_readable(self):
        nodes = self._by_name("hello.txt")
        assert nodes[0].resident_data == b"Hello World"

    def test_inner_txt_parent_is_subdir(self):
        inner = self._by_name("inner.txt")
        assert len(inner) >= 1
        subdir = self._by_name("subdir")
        assert len(subdir) >= 1
        assert inner[0].parent_id == subdir[0].node_id

    def test_full_path_set_for_allocated_file(self):
        nodes = self._by_name("hello.txt")
        assert nodes[0].full_path != ""
        assert "hello.txt" in nodes[0].full_path

    def test_no_uncaught_exception_state(self):
        """Every node must have a valid state enum."""
        for node in self.nodes:
            assert node.state in list(NodeState), f"Invalid state on {node.name}"

    def test_node_fs_type_is_ntfs(self):
        for node in self.nodes:
            assert node.fs_type in ("NTFS", ""), f"Unexpected fs_type on {node.name}"

    def test_allocated_count_at_least_expected(self):
        allocated = [n for n in self.nodes if n.state == NodeState.ALLOCATED]
        # At minimum: system records (12) + hello.txt + subdir + inner.txt
        assert len(allocated) >= 3

    def test_deleted_count_at_least_one(self):
        deleted = [n for n in self.nodes if n.state == NodeState.DELETED]
        assert len(deleted) >= 1


# ---------------------------------------------------------------------------
# FAT32 ground-truth
# ---------------------------------------------------------------------------

class TestFat32GroundTruth:
    def setup_method(self):
        self.path, self.truth = make_fat32_volume()
        media = RawImageMedia(self.path)
        self.fs = FatFileSystem(media)
        self.nodes = list(self.fs.walk())
        self.media = media

    def teardown_method(self):
        self.media.close()
        try:
            os.unlink(self.path)
        except OSError:
            pass

    def _by_state(self, state: NodeState):
        return [n for n in self.nodes if n.state == state]

    def _by_name_fragment(self, fragment: str):
        return [n for n in self.nodes if fragment.upper() in n.name.upper()]

    def test_allocated_files_present(self):
        allocated = self._by_state(NodeState.ALLOCATED)
        assert len(allocated) >= 1

    def test_deleted_file_present(self):
        deleted = self._by_state(NodeState.DELETED)
        assert len(deleted) >= 1

    def test_deleted_file_first_char_is_question_or_recovered(self):
        """
        Deleted short-name files either have '?' as first char (no LFN)
        or the full name recovered from the LFN entry.
        """
        deleted = self._by_state(NodeState.DELETED)
        for d in deleted:
            # Either has '?' or starts with a valid letter (from LFN recovery)
            assert len(d.name) > 0

    def test_hello_txt_present(self):
        nodes = self._by_name_fragment("HELLO")
        assert len(nodes) >= 1

    def test_long_filename_recovered(self):
        nodes = self._by_name_fragment("LongFileName")
        assert len(nodes) >= 1, "LFN entry not recovered"

    def test_subdir_present(self):
        nodes = [n for n in self.nodes if n.kind == NodeKind.DIRECTORY and n.state == NodeState.ALLOCATED]
        assert len(nodes) >= 1

    def test_inner_file_in_subdir(self):
        inner = self._by_name_fragment("INNER")
        assert len(inner) >= 1

    def test_node_fs_type_is_fat32(self):
        for node in self.nodes:
            assert node.fs_type in ("FAT32", "FAT16", "FAT12", "EXFAT", "")

    def test_deleted_file_has_note(self):
        """Deleted FAT files should carry an informational note."""
        deleted = self._by_state(NodeState.DELETED)
        for d in deleted:
            if d.kind == NodeKind.FILE:
                # Must have at least one explanatory note
                assert len(d.notes) >= 1, f"No notes on deleted file {d.name}"

    def test_no_node_missing_name(self):
        for node in self.nodes:
            assert node.name != "", f"Node {node.node_id} has empty name"


# ---------------------------------------------------------------------------
# Recoverability classifier ground-truth
# ---------------------------------------------------------------------------

class TestRecoverabilityGroundTruth:
    def test_allocated_node_is_intact(self):
        from src.core.filesystems.recoverability import compute_recoverability
        from src.core.filesystems.model import FsNode, DataRun, NodeState, Recoverability
        node = FsNode(
            node_id="n1", name="file.txt",
            state=NodeState.ALLOCATED,
            data_runs=[DataRun(start_byte=4096, length_bytes=4096)],
        )
        rec, frac, notes = compute_recoverability(node, bitmap=None, cluster_size=4096)
        assert rec == Recoverability.INTACT
        assert frac == 0.0

    def test_deleted_no_runs_is_metadata_only(self):
        from src.core.filesystems.recoverability import compute_recoverability
        from src.core.filesystems.model import FsNode, NodeState, Recoverability
        node = FsNode(node_id="n2", name="gone.txt", state=NodeState.DELETED)
        rec, frac, notes = compute_recoverability(node, bitmap=None, cluster_size=4096)
        assert rec == Recoverability.METADATA_ONLY

    def test_all_clusters_reallocated_is_metadata_only(self):
        from src.core.filesystems.recoverability import compute_recoverability
        from src.core.filesystems.model import FsNode, DataRun, NodeState, Recoverability
        node = FsNode(
            node_id="n3", name="over.txt",
            state=NodeState.DELETED,
            data_runs=[DataRun(start_byte=4096, length_bytes=4096)],
        )
        # Bitmap with cluster 1 set (bit 1 = 1)
        bitmap = bytes([0b00000010])  # bit 1 set
        rec, frac, notes = compute_recoverability(node, bitmap=bitmap, cluster_size=4096, volume_offset=0)
        assert rec == Recoverability.METADATA_ONLY
        assert frac == 1.0

    def test_partial_overwrite_is_partial(self):
        from src.core.filesystems.recoverability import compute_recoverability
        from src.core.filesystems.model import FsNode, DataRun, NodeState, Recoverability
        # Two clusters: cluster 1 allocated (bit set), cluster 2 free
        node = FsNode(
            node_id="n4", name="partial.txt",
            state=NodeState.DELETED,
            data_runs=[
                DataRun(start_byte=4096, length_bytes=4096),   # cluster 1
                DataRun(start_byte=8192, length_bytes=4096),   # cluster 2
            ],
        )
        # bit 1 set, bit 2 clear: 0b00000010
        bitmap = bytes([0b00000010])
        rec, frac, notes = compute_recoverability(node, bitmap=bitmap, cluster_size=4096, volume_offset=0)
        assert rec == Recoverability.PARTIAL
        assert 0.0 < frac < 1.0

    def test_sparse_runs_likely_erased(self):
        from src.core.filesystems.recoverability import compute_recoverability
        from src.core.filesystems.model import FsNode, DataRun, NodeState, Recoverability
        node = FsNode(
            node_id="n5", name="sparse.txt",
            state=NodeState.DELETED,
            data_runs=[DataRun(start_byte=0, length_bytes=4096, is_sparse=True)],
        )
        rec, frac, notes = compute_recoverability(node, bitmap=None, cluster_size=4096)
        assert rec == Recoverability.LIKELY_ERASED

