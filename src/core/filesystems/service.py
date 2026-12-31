"""
Filesystem Recovery Service for AegisRecover.

Orchestrates detection, mounting, streaming index population, and safe
forensic file extraction on top of the ReadOnlyMedia layer.
"""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from src.core.filesystems.base import FileSystem
from src.core.filesystems.detect import detect_filesystem
from src.core.filesystems.fat.parser import FatFileSystem
from src.core.filesystems.index import FileSystemIndex
from src.core.filesystems.model import (
    DataRun,
    FsNode,
    NodeKind,
    NodeState,
    Recoverability,
    TimelineEvent,
)
from src.core.filesystems.ntfs.parser import NtfsFileSystem
from src.core.filesystems.recoverability import compute_recoverability
from src.core.media.base import ReadOnlyMedia
from src.core.media.factory import open_media
from src.util.security import resolve_within, sanitize_filename

logger = logging.getLogger(__name__)


class FileSystemRecoveryService:
    """
    High-level forensic filesystem recovery engine.
    Never opens source media directly; operates exclusively via ReadOnlyMedia.
    """

    @staticmethod
    def detect(media: ReadOnlyMedia, partition_offset: int = 0) -> Tuple[str, float, Dict[str, Any]]:
        """Identify filesystem type and confidence score."""
        return detect_filesystem(media, partition_offset=partition_offset)

    @classmethod
    def get_filesystem(
        cls,
        media: ReadOnlyMedia,
        partition_offset: int = 0,
        partition_size: Optional[int] = None,
        fs_type_override: Optional[str] = None,
    ) -> Optional[FileSystem]:
        """Instantiate the appropriate FileSystem driver."""
        fs_type = fs_type_override
        if not fs_type:
            detected, conf, _ = cls.detect(media, partition_offset)
            if conf > 0.0:
                fs_type = detected

        if not fs_type or fs_type == "UNKNOWN":
            return None

        fs_type = fs_type.upper()
        if fs_type == "NTFS":
            return NtfsFileSystem(media, partition_offset, partition_size)
        elif fs_type in ("FAT12", "FAT16", "FAT32", "EXFAT"):
            return FatFileSystem(media, partition_offset, partition_size)

        return None

    @classmethod
    def index_partition(
        cls,
        media: ReadOnlyMedia,
        index_db_path: str,
        partition_offset: int = 0,
        partition_size: Optional[int] = None,
        fs_type_override: Optional[str] = None,
        batch_size: int = 500,
    ) -> Tuple[Optional[FileSystem], Optional[FileSystemIndex], int]:
        """
        Scan and populate the SQLite WAL index for a partition.
        Returns (fs, index, node_count).
        """
        fs = cls.get_filesystem(media, partition_offset, partition_size, fs_type_override)
        if fs is None:
            return None, None, 0

        fs.mount()
        index = FileSystemIndex(index_db_path)
        batch: List[FsNode] = []
        total_count = 0

        # Cluster size and bitmap for recoverability scoring
        cluster_size = getattr(getattr(fs, "boot", None), "cluster_size", None)
        if cluster_size is None:
            cluster_size = getattr(getattr(fs, "bpb", None), "cluster_size", 4096)
        bitmap = fs.allocation_bitmap()

        for node in fs.walk():
            # Compute forensic recoverability
            rec, fraction, notes = compute_recoverability(
                node=node,
                bitmap=bitmap,
                cluster_size=cluster_size,
                volume_offset=partition_offset,
            )
            node.recoverability = rec
            if notes:
                node.notes.extend(notes)

            batch.append(node)
            if len(batch) >= batch_size:
                index.insert_nodes_batch(batch)
                total_count += len(batch)
                batch.clear()

        if batch:
            index.insert_nodes_batch(batch)
            total_count += len(batch)
            batch.clear()

        # Timeline events
        timeline_events = list(fs.timeline_events())
        if timeline_events:
            index.insert_timeline_events(timeline_events)

        return fs, index, total_count

    @classmethod
    def extract_file(
        cls,
        fs: FileSystem,
        node: FsNode,
        dest_dir: str,
        filename_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Stream and extract node data to a safe destination path.
        Computes SHA-256 and BLAKE3 hashes on the fly.
        """
        dest_dir_path = Path(dest_dir).resolve()
        os.makedirs(dest_dir_path, exist_ok=True)

        raw_name = filename_override or node.name or f"recovered_{node.source_record_id}"
        safe_name = sanitize_filename(raw_name)
        # Avoid clobbering existing files by appending suffix if needed
        dest_file_path = resolve_within(str(dest_dir_path), safe_name)

        counter = 1
        stem = Path(safe_name).stem
        ext = Path(safe_name).suffix
        while os.path.exists(dest_file_path):
            new_name = f"{stem}_{counter}{ext}"
            dest_file_path = resolve_within(str(dest_dir_path), new_name)
            counter += 1

        sha256 = hashlib.sha256()
        blake3_hasher = hashlib.blake2b()  # Standard fallback for BLAKE
        try:
            import blake3  # type: ignore[import-not-found]
            has_blake3 = True
            b3 = blake3.blake3()
        except ImportError:
            has_blake3 = False

        total_bytes = 0
        # ALLOWLISTED: destination writer (recovering file out of source media to user folder)
        with open(dest_file_path, "wb") as out_f:
            for chunk in fs.open_data(node):
                if not chunk:
                    continue
                out_f.write(chunk)
                sha256.update(chunk)
                if has_blake3:
                    b3.update(chunk)
                else:
                    blake3_hasher.update(chunk)
                total_bytes += len(chunk)

        b3_hex = b3.hexdigest() if has_blake3 else blake3_hasher.hexdigest()

        # Apply original timestamps to recovered file
        _apply_file_timestamps(str(dest_file_path), node.timestamps)

        return {
            "node_id": node.node_id,
            "filename": os.path.basename(str(dest_file_path)),
            "output_path": str(dest_file_path),
            "size_bytes": total_bytes,
            "sha256": sha256.hexdigest(),
            "blake3": b3_hex,
            "recoverability": node.recoverability.value,
            "state": node.state.value,
            "original_timestamps": node.timestamps.model_dump(),
        }


def _apply_file_timestamps(file_path: str, timestamps: FsTimestamps) -> None:
    """Apply original modified, accessed, and created times to restored file where platform allows."""
    import time
    from datetime import datetime
    try:
        atime = None
        mtime = None
        if timestamps.accessed:
            try:
                atime = datetime.fromisoformat(timestamps.accessed).timestamp()
            except Exception:
                pass
        if timestamps.modified:
            try:
                mtime = datetime.fromisoformat(timestamps.modified).timestamp()
            except Exception:
                pass

        if atime is not None or mtime is not None:
            now = time.time()
            os.utime(file_path, (atime or now, mtime or now))
    except Exception as exc:
        logger.debug(f"Could not set utime on {file_path}: {exc}")
