"""
Complete NTFS filesystem implementation for AegisRecover.
Streamed MFT record parsing, path reconstruction, orphan isolation,
and cluster allocation bitmap integration.
"""

from typing import Iterator, List, Optional, Dict, Any

from src.core.filesystems.base import FileSystem
from src.core.filesystems.model import FsNode, NodeKind, NodeState, TimelineEvent
from src.core.filesystems.ntfs.boot import NtfsBootSector
from src.core.filesystems.ntfs.mft import parse_mft_record
from src.core.filesystems.ntfs.usn import parse_usn_records
from src.core.media.base import ReadOnlyMedia


class NtfsFileSystem(FileSystem):
    """
    Forensic read-only NTFS driver.
    """

    def __init__(self, media: ReadOnlyMedia, partition_offset: int = 0, partition_size: Optional[int] = None):
        super().__init__(media, partition_offset, partition_size)
        self.boot: Optional[NtfsBootSector] = None
        self.mft_offset: int = 0
        self._bitmap_bytes: Optional[bytes] = None
        self._cached_nodes: Dict[str, FsNode] = {}
        self._parent_map: Dict[str, str] = {}  # node_id -> full_path
        self._usn_data_bytes: Optional[bytes] = None
        self.walk_stats: Dict[str, Any] = {
            "records_scanned": 0,
            "allocated_nodes": 0,
            "deleted_nodes": 0,
            "orphan_nodes": 0,
            "corrupted_nodes": 0,
        }

    def probe(self) -> float:
        """Probe for valid NTFS boot sector."""
        boot_data = self.media.read_at(self.partition_offset, 512)
        if len(boot_data) >= 512 and boot_data[3:7] == b"NTFS":
            return 1.0
        return 0.0

    def mount(self) -> None:
        """Parse boot sector and locate primary/mirrored $MFT."""
        boot_data = self.media.read_at(self.partition_offset, 512)
        self.boot = NtfsBootSector.from_bytes(boot_data)
        self.mft_offset = self.boot.locate_mft_offset(self.media, self.partition_offset)
        self.is_mounted = True

        # Read $MFT record 0 to parse $MFT data runs if needed
        rec0_bytes = self.media.read_at(self.mft_offset, self.boot.record_size)
        rec0, _ = parse_mft_record(rec0_bytes, 0, self.boot.cluster_size, self.boot.volume_size)
        if rec0 and rec0.data_runs:
            self._mft_runs = rec0.data_runs
        else:
            self._mft_runs = []

        # Read $Bitmap (Record 6) to initialize cluster allocation map
        rec6_bytes = self._read_mft_records(6, 1)
        rec6, _ = parse_mft_record(rec6_bytes, 6, self.boot.cluster_size, self.boot.volume_size)
        if rec6:
            # Stream the first 1MB of the bitmap for allocation cross-checks
            chunks = []
            total = 0
            for chunk in self.open_data(rec6, chunk_size=65536):
                chunks.append(chunk)
                total += len(chunk)
                if total >= 2 * 1024 * 1024:  # 2MB bitmap ceiling (covers 64GB disk)
                    break
            self._bitmap_bytes = b"".join(chunks)

    def _read_mft_records(self, start_record_idx: int, count: int) -> bytes:
        """
        Read ``count`` contiguous MFT records starting at virtual record index ``start_record_idx``.
        Translates across ``self._mft_runs`` when $MFT is fragmented, falling back to linear
        ``self.mft_offset`` only if runlist metadata is unavailable.
        """
        assert self.boot is not None
        rec_size = self.boot.record_size
        v_start = start_record_idx * rec_size
        total_len = count * rec_size

        runs = getattr(self, "_mft_runs", None) or []
        if not runs:
            return self.media.read_at(self.mft_offset + v_start, total_len)

        chunks: List[bytes] = []
        v_cursor = v_start
        remaining = total_len

        run_v_base = 0
        for run in runs:
            run_len = run.length_bytes
            run_v_end = run_v_base + run_len
            if remaining <= 0:
                break
            if v_cursor < run_v_end and v_cursor >= run_v_base:
                offset_in_run = v_cursor - run_v_base
                take = min(remaining, run_len - offset_in_run)
                if run.is_sparse or run.start_byte == 0:
                    chunks.append(bytes(take))
                else:
                    abs_off = self.partition_offset + run.start_byte + offset_in_run
                    chunks.append(self.media.read_at(abs_off, take))
                v_cursor += take
                remaining -= take
            run_v_base = run_v_end

        return b"".join(chunks)

    def walk(self) -> Iterator[FsNode]:
        """
        Stream all MFT records (allocated and deleted).
        Reconstructs full paths and resolves orphans.
        """
        if not self.is_mounted or not self.boot:
            self.mount()

        assert self.boot is not None
        rec_size = self.boot.record_size
        cluster_size = self.boot.cluster_size
        vol_size = self.boot.volume_size

        # Pass 1: Stream MFT records and build parent map
        # Root directory is record 5
        self._parent_map["ntfs:rec5"] = ""
        self.walk_stats = {
            "records_scanned": 0,
            "allocated_nodes": 0,
            "deleted_nodes": 0,
            "orphan_nodes": 0,
            "corrupted_nodes": 0,
        }
        nodes_collected: List[FsNode] = []

        runs = getattr(self, "_mft_runs", None) or []
        if runs:
            mft_total_records = sum(r.length_bytes for r in runs) // rec_size
            max_records = min(max(mft_total_records, 64), 500000)
        else:
            max_records = 100000
        records_per_read = 64
        record_idx = 0

        while record_idx < max_records:
            batch_count = min(records_per_read, max_records - record_idx)
            chunk = self._read_mft_records(record_idx, batch_count)
            if not chunk or len(chunk) < rec_size:
                break

            actual_records = len(chunk) // rec_size
            for r in range(actual_records):
                curr_id = record_idx + r
                self.walk_stats["records_scanned"] = int(self.walk_stats.get("records_scanned", 0)) + 1
                rec_bytes = chunk[r * rec_size : (r + 1) * rec_size]

                primary, ads = parse_mft_record(rec_bytes, curr_id, cluster_size, vol_size)
                if primary:
                    # Check for $UsnJrnl in record 38 or metadata
                    if curr_id == 38 or primary.name == "$UsnJrnl":
                        if primary.resident_data:
                            self._usn_data_bytes = primary.resident_data

                    nodes_collected.append(primary)
                    for ad in ads:
                        nodes_collected.append(ad)

            record_idx += actual_records

        # Pass 2: Path reconstruction and orphan assignment
        # Resolve path hierarchy: root (rec 5) -> children
        for node in nodes_collected:
            if node.source_record_id == 5:
                node.full_path = "/"
                continue

            # Build path by walking parent references
            path_parts = [node.name]
            curr_parent = node.parent_id
            visited = {node.node_id}
            is_orphan = False

            while curr_parent and curr_parent not in visited:
                visited.add(curr_parent)
                parent_node = next((n for n in nodes_collected if n.node_id == curr_parent), None)
                if not parent_node or parent_node.source_record_id == curr_parent:
                    is_orphan = True
                    break
                if parent_node.source_record_id == 5:
                    break
                path_parts.insert(0, parent_node.name)
                curr_parent = parent_node.parent_id

            if is_orphan:
                node.full_path = f"$Orphan/{'/'.join(path_parts)}"
                if node.state == NodeState.ALLOCATED:
                    node.state = NodeState.ORPHAN
                node.notes.append("Parent directory missing or reused; isolated under $Orphan")
            else:
                node.full_path = "/" + "/".join(path_parts)

            self._cached_nodes[node.node_id] = node
            if node.state == NodeState.DELETED:
                self.walk_stats["deleted_nodes"] = int(self.walk_stats.get("deleted_nodes", 0)) + 1
            elif node.state == NodeState.ALLOCATED:
                self.walk_stats["allocated_nodes"] = int(self.walk_stats.get("allocated_nodes", 0)) + 1
            elif node.state == NodeState.ORPHAN:
                self.walk_stats["orphan_nodes"] = int(self.walk_stats.get("orphan_nodes", 0)) + 1
            elif node.state == NodeState.CORRUPTED:
                self.walk_stats["corrupted_nodes"] = int(self.walk_stats.get("corrupted_nodes", 0)) + 1
            yield node

    def get_node(self, node_id: str) -> Optional[FsNode]:
        """Fetch node by node_id."""
        return self._cached_nodes.get(node_id)

    def children(self, parent_id: Optional[str] = None) -> List[FsNode]:
        """Return immediate children of parent_id."""
        target_parent = parent_id or "ntfs:rec5"
        return [n for n in self._cached_nodes.values() if n.parent_id == target_parent]

    def allocation_bitmap(self) -> Optional[bytes]:
        """Return cached $Bitmap content."""
        return self._bitmap_bytes

    def timeline_events(self) -> Iterator[TimelineEvent]:
        """Stream USN journal timeline events if available."""
        if self._usn_data_bytes:
            yield from parse_usn_records(self._usn_data_bytes)

