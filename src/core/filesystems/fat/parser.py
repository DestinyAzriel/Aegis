"""
FAT12/FAT16/FAT32/exFAT filesystem driver for AegisRecover.

Implements probe(), mount(), walk() (allocated + deleted), open_data(),
allocation_bitmap(), and children() on top of the read-only media layer.
Every read goes through self.media.read_at(); no direct file/device open.
"""

from __future__ import annotations

from collections import deque
import logging
import struct
from typing import Any, Deque, Dict, Iterator, List, Optional, Set, Tuple

from src.core.filesystems.base import FileSystem
from src.core.filesystems.fat.bpb import FatBpb
from src.core.filesystems.fat.directory import parse_fat_directory_entries
from src.core.filesystems.fat.exfat import parse_exfat_directory_entries
from src.core.filesystems.fat.fat_table import (
    clusters_to_data_runs,
    get_fat_entry,
    walk_cluster_chain,
)
from src.core.filesystems.model import (
    DataRun,
    FsNode,
    FsTimestamps,
    NodeKind,
    NodeState,
    Recoverability,
    TimelineEvent,
)
from src.core.media.base import ReadOnlyMedia

logger = logging.getLogger(__name__)

# Maximum FAT table size to cache in memory (32 MB; covers a ~1 TB FAT32 volume)
_MAX_FAT_CACHE_BYTES = 32 * 1024 * 1024


class FatFileSystem(FileSystem):
    """
    Forensic read-only FAT12/16/32/exFAT driver.

    Reads exclusively through self.media (ReadOnlyMedia). Never opens the
    source image or device directly.
    """

    def __init__(
        self,
        media: ReadOnlyMedia,
        partition_offset: int = 0,
        partition_size: Optional[int] = None,
    ) -> None:
        super().__init__(media, partition_offset, partition_size)
        self.bpb: Optional[FatBpb] = None
        self._fat_bytes: Optional[bytes] = None
        self._cached_nodes: Dict[str, FsNode] = {}
        self._allocation_bitmap: Optional[bytes] = None  # only for exFAT
        self._visited_live_clusters: Set[int] = set()
        self._visited_deleted_clusters: Set[int] = set()
        self.walk_stats: Dict[str, Any] = self._new_walk_stats()

    @staticmethod
    def _new_walk_stats() -> Dict[str, Any]:
        return {
            "allocated_nodes": 0,
            "deleted_nodes": 0,
            "orphan_nodes": 0,
            "corrupted_nodes": 0,
            "dir_entries_seen": 0,
            "deleted_entries_seen": 0,
            "lfn_entries_seen": 0,
            "lfn_assembled": 0,
            "lfn_checksum_mismatches": 0,
            "exfat_entry_sets_seen": 0,
            "exfat_no_fat_chain_entries": 0,
            "allocation_bitmap_bytes": 0,
        }

    # ------------------------------------------------------------------
    # FileSystem abstract implementation
    # ------------------------------------------------------------------

    def probe(self) -> float:
        """Return 1.0 if the boot sector looks like any FAT variant."""
        boot = self.media.read_at(self.partition_offset, 512)
        if len(boot) < 512:
            return 0.0
        # exFAT OEM ID
        if boot[3:11] == b"EXFAT   ":
            return 1.0
        # FAT family boot signature
        if boot[510:512] == b"\x55\xAA":
            bps = int.from_bytes(boot[11:13], "little")
            spc = boot[13]
            if bps in (512, 1024, 2048, 4096) and spc in (1, 2, 4, 8, 16, 32, 64, 128):
                return 1.0
        return 0.0

    def mount(self) -> None:
        """Parse BPB and load the FAT table (up to _MAX_FAT_CACHE_BYTES)."""
        boot = self.media.read_at(self.partition_offset, 512)
        self.bpb = FatBpb(boot)

        fat_start = self.partition_offset + self.bpb.fat_offset
        if self.bpb.is_exfat:
            fat_read_len = min(self.bpb.fat_length, _MAX_FAT_CACHE_BYTES)
        else:
            fat_read_len = min(
                self.bpb.sectors_per_fat * self.bpb.bytes_per_sector,
                _MAX_FAT_CACHE_BYTES,
            )
        self._fat_bytes = self.media.read_at(fat_start, fat_read_len)
        self.is_mounted = True

        # Load exFAT Allocation Bitmap (entry type 0x81 in root directory)
        if self.bpb.is_exfat:
            try:
                root_bytes = self._read_cluster_chain_bytes(self.bpb.root_cluster)
                off = 0
                while off + 32 <= len(root_bytes):
                    etype = root_bytes[off]
                    if etype == 0x00:
                        break
                    if etype == 0x81:  # Allocation Bitmap directory entry
                        bm_cluster = struct.unpack_from("<I", root_bytes, off + 20)[0]
                        bm_length = struct.unpack_from("<Q", root_bytes, off + 24)[0]
                        if bm_cluster >= 2 and bm_length > 0:
                            capped_len = min(int(bm_length), 64 * 1024 * 1024)
                            raw_bm = self._read_cluster_chain_bytes(
                                bm_cluster,
                                max_bytes=capped_len,
                                no_fat_chain=True,
                                expected_size=capped_len,
                            )
                            self._allocation_bitmap = raw_bm[:capped_len]
                        break
                    off += 32
            except Exception as exc:  # noqa: BLE001
                logger.debug("exFAT Allocation Bitmap load failed: %s", exc)

        logger.debug(
            "FAT mount: type=%s clusters=%d fat_bytes_cached=%d",
            self.bpb.fat_type,
            self.bpb.total_clusters,
            len(self._fat_bytes) if self._fat_bytes else 0,
        )

    def walk(self) -> Iterator[FsNode]:
        """
        Yield all FAT nodes (allocated + deleted) starting from the root.

        Uses a two-pass breadth-first traversal so all live directories and their
        allocated clusters are discovered before deleted subdirectories are probed.
        This prevents Windows folder renames (which leave a deleted alias pointing
        to the same cluster as the renamed live folder) or reallocated directory
        clusters from mislabeling live allocated files as DELETED.
        """
        if not self.is_mounted or self.bpb is None:
            self.mount()

        assert self.bpb is not None
        assert self._fat_bytes is not None

        self._visited_live_clusters = set()
        self._visited_deleted_clusters = set()
        self.walk_stats = self._new_walk_stats()
        self.walk_stats["allocation_bitmap_bytes"] = len(self._allocation_bitmap) if self._allocation_bitmap else 0

        yield from self._walk_bfs()

    def get_node(self, node_id: str) -> Optional[FsNode]:
        """Fetch a node that was yielded by walk()."""
        return self._cached_nodes.get(node_id)

    def children(self, parent_id: Optional[str] = None) -> List[FsNode]:
        """Return direct children of a directory (by parent_id)."""
        return [n for n in self._cached_nodes.values() if n.parent_id == parent_id]

    def allocation_bitmap(self) -> Optional[bytes]:
        """Return the exFAT allocation bitmap bytes, or None for FAT12/16/32."""
        return self._allocation_bitmap

    def timeline_events(self) -> Iterator[TimelineEvent]:
        """FAT has no USN journal; yields nothing."""
        return iter(())

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _cluster_to_offset(self, cluster: int) -> int:
        """Convert a data cluster number to a byte offset within the volume."""
        assert self.bpb is not None
        return int(self.partition_offset + self.bpb.data_start_offset + (cluster - 2) * self.bpb.cluster_size)

    def _read_cluster(self, cluster: int) -> bytes:
        """Read one cluster from the volume."""
        assert self.bpb is not None
        return self.media.read_at(self._cluster_to_offset(cluster), self.bpb.cluster_size)

    def _is_cluster_free(self, cluster: int) -> Optional[bool]:
        """Return True if ``cluster`` is marked free in bitmap/FAT, False if allocated, else None."""
        assert self.bpb is not None and self._fat_bytes is not None
        if cluster < 2 or cluster >= self.bpb.total_clusters + 2:
            return None
        if self.bpb.is_exfat:
            if not self._allocation_bitmap:
                return None
            bit_idx = cluster - 2
            byte_idx = bit_idx // 8
            if byte_idx >= len(self._allocation_bitmap):
                return None
            return not bool(self._allocation_bitmap[byte_idx] & (1 << (bit_idx % 8)))
        fat_val = get_fat_entry(self._fat_bytes, cluster, self.bpb.fat_type)
        return fat_val == 0

    def _read_cluster_chain_bytes(
        self,
        start_cluster: int,
        max_bytes: int = 8 * 1024 * 1024,
        no_fat_chain: bool = False,
        expected_size: Optional[int] = None,
    ) -> bytes:
        """Read bytes across a FAT chain or contiguous exFAT NoFatChain run, capped at max_bytes."""
        assert self.bpb is not None and self._fat_bytes is not None
        cs = self.bpb.cluster_size
        max_clus = self.bpb.total_clusters + 2
        if start_cluster < 2 or start_cluster >= max_clus:
            return b""

        if self.bpb.is_exfat and no_fat_chain:
            target = min(expected_size if expected_size and expected_size > 0 else cs, max_bytes)
            needed = max(1, (target + cs - 1) // cs)
            chain = [c for c in range(start_cluster, min(max_clus, start_cluster + needed))]
        else:
            chain = walk_cluster_chain(self._fat_bytes, start_cluster, self.bpb.fat_type)

        chunks: List[bytes] = []
        total = 0
        for c in chain:
            if total >= max_bytes or c < 2 or c >= max_clus:
                break
            data = self._read_cluster(c)
            chunks.append(data)
            total += len(data)
        return b"".join(chunks)

    def _read_and_parse_dir(
        self,
        cluster: int,
        *,
        no_fat_chain: bool,
        expected_size: Optional[int],
    ) -> List[Dict[str, Any]]:
        """Read directory cluster bytes and parse FAT or exFAT entries."""
        assert self.bpb is not None and self._fat_bytes is not None
        if self.bpb.fat_type in ("FAT12", "FAT16") and cluster == 0:
            root_offset = (
                self.partition_offset
                + self.bpb.reserved_sectors * self.bpb.bytes_per_sector
                + self.bpb.num_fats * self.bpb.sectors_per_fat * self.bpb.bytes_per_sector
            )
            dir_len = self.bpb.root_entries_count * 32
            dir_bytes = self.media.read_at(root_offset, dir_len)
            dir_offset_abs = root_offset
        else:
            dir_bytes = self._read_cluster_chain_bytes(
                cluster,
                no_fat_chain=no_fat_chain,
                expected_size=expected_size,
            )
            dir_offset_abs = self._cluster_to_offset(cluster)

        if self.bpb.is_exfat:
            return parse_exfat_directory_entries(
                dir_bytes,
                base_offset=dir_offset_abs,
                stats=self.walk_stats,
            )
        return parse_fat_directory_entries(
            dir_bytes,
            self.bpb.fat_type,
            base_offset=dir_offset_abs,
            stats=self.walk_stats,
        )

    def _build_node_from_entry(
        self,
        e: Dict[str, Any],
        parent_id: Optional[str],
        parent_path: str,
        *,
        force_deleted: bool,
    ) -> FsNode:
        """Construct an FsNode and update walk telemetry from a parsed FAT/exFAT entry."""
        assert self.bpb is not None and self._fat_bytes is not None
        cs = self.bpb.cluster_size
        max_clus = self.bpb.total_clusters + 2

        name: str = e["name"]
        is_dir: bool = e["is_directory"]
        is_deleted: bool = bool(e["is_deleted"] or force_deleted)
        start_cluster: int = e["start_cluster"]
        size_bytes: int = e["size_bytes"]
        entry_no_fat_chain: bool = bool(e.get("no_fat_chain", False))
        timestamps: FsTimestamps = e["timestamps"]

        node_id = f"fat:{parent_path}/{name}:{e['entry_offset']}"
        safe_path = f"{parent_path}/{name}".lstrip("/")

        notes: List[str] = []
        recoverability = Recoverability.INTACT
        data_runs: List[DataRun] = []
        overwritten_frac = 0.0

        if is_deleted and start_cluster >= 2 and not is_dir:
            needed_clusters = max(1, (size_bytes + cs - 1) // cs) if size_bytes > 0 else 0
            if needed_clusters > 0 and start_cluster < max_clus:
                if self.bpb.is_exfat and entry_no_fat_chain:
                    chain = [start_cluster]
                else:
                    chain = walk_cluster_chain(
                        self._fat_bytes,
                        start_cluster,
                        self.bpb.fat_type,
                        max_clusters=needed_clusters,
                    )
                overwritten_clusters = 0
                if self._is_cluster_free(start_cluster) is False:
                    overwritten_clusters += 1

                curr = chain[-1] + 1 if chain else start_cluster + 1
                while len(chain) < needed_clusters and curr < max_clus:
                    if self._is_cluster_free(curr) is False:
                        overwritten_clusters += 1
                    chain.append(curr)
                    curr += 1

                if chain:
                    data_runs = clusters_to_data_runs(
                        chain,
                        cs,
                        self.bpb.data_start_offset,
                        size_bytes,
                    )
                    overwritten_frac = round(overwritten_clusters / max(1, needed_clusters), 4)
                    if overwritten_clusters >= len(chain):
                        notes.append(
                            "All freed clusters appear reused by newer files; recovery unlikely."
                        )
                        recoverability = Recoverability.METADATA_ONLY
                    elif len(chain) < needed_clusters or overwritten_clusters > 0:
                        notes.append(
                            "Some freed clusters appear overwritten by newer files; data may be incomplete"
                        )
                        recoverability = Recoverability.PARTIAL
                    elif not (self.bpb.is_exfat and entry_no_fat_chain):
                        notes.append("Reconstructed contiguous clusters from freed start cluster")
                else:
                    notes.append("Start cluster outside volume bounds; metadata only")
                    recoverability = Recoverability.METADATA_ONLY
        elif not is_deleted and start_cluster >= 2 and not is_dir:
            if self.bpb.is_exfat and entry_no_fat_chain:
                needed_clusters = max(1, (size_bytes + cs - 1) // cs) if size_bytes > 0 else 0
                chain = [c for c in range(start_cluster, min(max_clus, start_cluster + needed_clusters))]
            else:
                chain = walk_cluster_chain(self._fat_bytes, start_cluster, self.bpb.fat_type)
            data_runs = clusters_to_data_runs(
                chain,
                cs,
                self.bpb.data_start_offset,
                size_bytes,
            )

        if e.get("first_char_reconstructed"):
            notes.append("First character of filename unknown; shown as '?'")

        state = NodeState.DELETED if is_deleted else NodeState.ALLOCATED
        kind = NodeKind.DIRECTORY if is_dir else NodeKind.FILE
        attrs = dict(e.get("attributes", {}))
        if overwritten_frac > 0.0:
            attrs["overwritten_fraction"] = overwritten_frac

        node = FsNode(
            node_id=node_id,
            parent_id=parent_id,
            name=name,
            full_path=f"/{safe_path}",
            kind=kind,
            state=state,
            size_bytes=size_bytes,
            timestamps=timestamps,
            data_runs=data_runs,
            attributes=attrs,
            fs_type=self.bpb.fat_type,
            source_record_id=e["entry_offset"],
            recoverability=recoverability,
            notes=notes,
        )

        self._cached_nodes[node_id] = node
        if state == NodeState.DELETED:
            self.walk_stats["deleted_nodes"] = int(self.walk_stats.get("deleted_nodes", 0)) + 1
        elif state == NodeState.ALLOCATED:
            self.walk_stats["allocated_nodes"] = int(self.walk_stats.get("allocated_nodes", 0)) + 1
        elif state == NodeState.ORPHAN:
            self.walk_stats["orphan_nodes"] = int(self.walk_stats.get("orphan_nodes", 0)) + 1
        elif state == NodeState.CORRUPTED:
            self.walk_stats["corrupted_nodes"] = int(self.walk_stats.get("corrupted_nodes", 0)) + 1
        return node

    def _looks_like_deleted_dir(self, start_cluster: int) -> bool:
        """Probe first 32 bytes of a deleted subdirectory to ensure it is not live file data."""
        assert self.bpb is not None
        if self._is_cluster_free(start_cluster) is False:
            return False
        try:
            probe_dir = self.media.read_at(self._cluster_to_offset(start_cluster), 32)
            if len(probe_dir) < 32 or probe_dir[0] == 0x00:
                return False
            if self.bpb.is_exfat:
                return (probe_dir[0] & 0x7F) in (0x05, 0x01, 0x02, 0x03)
            attr_b = probe_dir[11]
            return attr_b == 0x0F or (attr_b & 0xC0) == 0
        except Exception:
            return False

    def _walk_bfs(self) -> Iterator[FsNode]:
        """Two-pass BFS: walk all live directories first, then freed deleted directories."""
        assert self.bpb is not None and self._fat_bytes is not None
        max_clus = self.bpb.total_clusters + 2

        live_queue: Deque[Tuple[int, Optional[str], str, int, bool, Optional[int]]] = deque(
            [(self.bpb.root_cluster, None, "", 0, False, None)]
        )
        del_queue: Deque[Tuple[int, Optional[str], str, int, bool, Optional[int]]] = deque()

        # Pass 1: Live directory tree
        while live_queue:
            cluster, parent_id, parent_path, depth, no_fat_chain, expected_size = live_queue.popleft()
            if depth > 32:
                continue
            is_fixed_root = self.bpb.fat_type in ("FAT12", "FAT16") and cluster == 0
            if not is_fixed_root:
                if cluster < 2 or cluster >= max_clus or cluster in self._visited_live_clusters:
                    continue
                self._visited_live_clusters.add(cluster)

            try:
                raw_entries = self._read_and_parse_dir(
                    cluster,
                    no_fat_chain=no_fat_chain,
                    expected_size=expected_size,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Error walking dir %s: %s", parent_path, exc)
                yield FsNode(
                    node_id=f"fat:error:{parent_path}",
                    parent_id=parent_id,
                    name=f"<walk error: {exc}>",
                    state=NodeState.CORRUPTED,
                    fs_type=self.bpb.fat_type,
                    notes=[f"Directory walk failed: {exc}"],
                )
                continue

            for e in raw_entries:
                node = self._build_node_from_entry(e, parent_id, parent_path, force_deleted=False)
                yield node
                sc = e["start_cluster"]
                if e["is_directory"] and 2 <= sc < max_clus:
                    safe_path = f"{parent_path}/{e['name']}".lstrip("/")
                    target_item = (
                        sc,
                        node.node_id,
                        safe_path,
                        depth + 1,
                        bool(e.get("no_fat_chain", False)),
                        e["size_bytes"],
                    )
                    if e["is_deleted"]:
                        del_queue.append(target_item)
                    elif sc not in self._visited_live_clusters:
                        live_queue.append(target_item)

        # Pass 2: Freed deleted subdirectories (excluding clusters owned by live dirs/files)
        while del_queue:
            cluster, parent_id, parent_path, depth, no_fat_chain, expected_size = del_queue.popleft()
            if depth >= 32 or cluster < 2 or cluster >= max_clus:
                continue
            if cluster in self._visited_live_clusters or cluster in self._visited_deleted_clusters:
                continue
            if not self._looks_like_deleted_dir(cluster):
                continue

            self._visited_deleted_clusters.add(cluster)
            try:
                raw_entries = self._read_and_parse_dir(
                    cluster,
                    no_fat_chain=bool(no_fat_chain or self.bpb.is_exfat),
                    expected_size=expected_size,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Error walking deleted subdir %s: %s", parent_path, exc)
                yield FsNode(
                    node_id=f"fat:error:{parent_path}",
                    parent_id=parent_id,
                    name=f"<walk error: {exc}>",
                    state=NodeState.CORRUPTED,
                    fs_type=self.bpb.fat_type,
                    notes=[f"Directory walk failed: {exc}"],
                )
                continue

            for e in raw_entries:
                node = self._build_node_from_entry(e, parent_id, parent_path, force_deleted=True)
                yield node
                sc = e["start_cluster"]
                if (
                    e["is_directory"]
                    and 2 <= sc < max_clus
                    and sc not in self._visited_live_clusters
                    and sc not in self._visited_deleted_clusters
                ):
                    safe_path = f"{parent_path}/{e['name']}".lstrip("/")
                    del_queue.append((
                        sc,
                        node.node_id,
                        safe_path,
                        depth + 1,
                        bool(e.get("no_fat_chain", False)),
                        e["size_bytes"],
                    ))

