"""
Forensic Carving Engine.
Coordinates multi-pattern matching, deep structural validation, unallocated range scanning,
deduplication against filesystem nodes, bifragment reassembly, and checkpointing.
"""

import hashlib
import time
from typing import Generator, Optional, List, Tuple, Dict, Any, Set, Callable
import logging

from src.core.carving.model import CarvedArtifact, ValidationResult
from src.core.carving.signatures import FileSignature, get_all_signatures
from src.core.carving.matcher import MultiPatternMatcher
from src.core.carving.deduplication import CarvingDeduplicator
from src.core.carving.unallocated_map import compute_carving_ranges, CarvingMode
from src.core.carving.bifragment import BifragmentCarver
from src.core.media.base import ReadOnlyMedia
from src.core.filesystems.base import FileSystem
from src.core.filesystems.index import FileSystemIndex

logger = logging.getLogger(__name__)


class CarvingEngine:
    """
    Forensic carving engine operating on ReadOnlyMedia streams.
    """

    def __init__(
        self,
        media: ReadOnlyMedia,
        matcher: Optional[MultiPatternMatcher] = None,
        deduplicator: Optional[CarvingDeduplicator] = None,
        bifragment: Optional[BifragmentCarver] = None,
        enable_bifragment: bool = False,
        chunk_size: int = 128 * 1024,
    ):
        self.media = media
        self.matcher = matcher or MultiPatternMatcher()
        self.deduplicator = deduplicator
        self.bifragment = bifragment if (bifragment or enable_bifragment) else None
        self.chunk_size = chunk_size
        self.stop_requested = False
        self.pause_requested = False

        self.metrics = {
            "bytes_scanned": 0,
            "artifacts_found": 0,
            "duplicates_linked": 0,
            "corrupted_detected": 0,
            "bifragment_recovered": 0,
        }
        self.last_carve_trace: Dict[str, Any] = {}

    def request_stop(self) -> None:
        """Halt carving cooperatively."""
        self.stop_requested = True

    def request_pause(self) -> None:
        """Signal engine to pause and emit checkpoint."""
        self.pause_requested = True

    def resume(self) -> None:
        """Clear pause signal."""
        self.pause_requested = False

    def carve(
        self,
        mode: CarvingMode = CarvingMode.FS_AWARE,
        fs: Optional[FileSystem] = None,
        index: Optional[FileSystemIndex] = None,
        partition_offset: int = 0,
        partition_size: Optional[int] = None,
        start_resume_offset: int = 0,
        deep_scan: bool = False,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        checkpoint_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        allocated_nodes: Optional[List[Any]] = None,
    ) -> Generator[CarvedArtifact, None, None]:
        """
        Execute carving scan across storage media according to CarvingMode.
        Yields validated CarvedArtifact instances.
        """
        # 1. Compute carving ranges
        ranges_list, effective_mode, notes = compute_carving_ranges(
            self.media,
            fs=fs,
            index=index,
            mode=mode.value if isinstance(mode, CarvingMode) else str(mode),
            partition_offset=partition_offset,
            partition_size=partition_size,
            allocated_nodes=allocated_nodes,
        )

        self.last_carve_trace = {
            "partition_offset": partition_offset,
            "partition_size": partition_size,
            "requested_mode": mode.value if isinstance(mode, CarvingMode) else str(mode),
            "effective_mode": effective_mode.value if hasattr(effective_mode, "value") else str(effective_mode),
            "notes": notes,
            "range_count": len(ranges_list),
            "total_carve_bytes": sum(span[1] for span in ranges_list),
            "sample_ranges_bytes": [[int(s), int(l)] for s, l in ranges_list[:20]],
        }

        seen_offsets: Set[int] = set()
        last_checkpoint_time = time.time()
        last_checkpoint_bytes = 0
        checkpoint_interval_sec = 10.0
        checkpoint_interval_bytes = 5000 * 512  # ~2.5 MB

        total_scan_bytes = sum(span[1] for span in ranges_list)

        for span_start, span_length in ranges_list:
            if self.stop_requested:
                break

            span_end = span_start + span_length
            if span_end <= start_resume_offset:
                continue

            current_start = max(span_start, start_resume_offset)

            # Process chunks through media layer.
            # Overlap of 32 bytes ensures magic bytes that straddle a chunk boundary
            # (max signature magic length is 16 bytes; 32 bytes is a safe margin)
            # are matched in the following chunk.  Deduplication by seen_offsets
            # prevents double-yielding the same artifact.
            _MAGIC_OVERLAP = 32
            for chunk_offset, chunk in self.media.iter_chunks(
                start=current_start,
                end=span_end,
                chunk_size=self.chunk_size,
                overlap=_MAGIC_OVERLAP,
                prefetch=True,
            ):
                if self.stop_requested:
                    break

                # Multi-pattern match candidate signatures
                for hit_offset, sig in self.matcher.match_chunk(chunk, chunk_offset):
                    if hit_offset in seen_offsets:
                        continue
                    if hit_offset < 0 or hit_offset >= self.media.size:
                        continue

                    # Read header for validation (favor chunk-local slice to avoid disk I/O)
                    header_len = max(sig.min_header_len, 4096)
                    chunk_rel = hit_offset - chunk_offset
                    if 0 <= chunk_rel and chunk_rel + header_len <= len(chunk):
                        header_bytes = chunk[chunk_rel : chunk_rel + header_len]
                    else:
                        header_bytes = self.media.read_at(hit_offset, header_len)
                    if not header_bytes:
                        continue

                    # Execute structural validator
                    if sig.validator:
                        res = sig.validator(header_bytes, self.media, hit_offset, sig.max_size)
                    else:
                        res = ValidationResult(
                            score=sig.base_confidence,
                            complete=True,
                            truncated=False,
                            reason="Signature matched",
                            detected_length=sig.min_header_len,
                        )

                    # Filter out clear false positives
                    if res.score < 0.2:
                        continue

                    # Attempt bifragment recovery if truncated and enabled (opt-in for deep scans)
                    reassembled_bytes = None
                    active_bifragment = self.bifragment if (self.bifragment or deep_scan) else (BifragmentCarver() if deep_scan else None)
                    if res.truncated and active_bifragment:
                        head_len = res.detected_length or len(header_bytes)
                        head_data = self.media.read_at(hit_offset, head_len)
                        if sig.name == "JPEG":
                            ok, reas, t_off, t_len = active_bifragment.try_reassemble_jpeg(
                                head_data, self.media, hit_offset + head_len
                            )
                        elif sig.name == "PNG":
                            ok, reas, t_off, t_len = active_bifragment.try_reassemble_png(
                                head_data, self.media, hit_offset + head_len
                            )
                        elif sig.name in ("ZIP_OOXML", "DOCX", "XLSX"):
                            ok, reas, t_off, t_len = active_bifragment.try_reassemble_zip(
                                head_data, self.media, hit_offset + head_len
                            )
                        else:
                            ok = False

                        if ok and reas:
                            reassembled_bytes = reas
                            res.complete = True
                            res.truncated = False
                            res.detected_length = len(reas)
                            res.score = min(1.0, res.score + 0.3)
                            self.metrics["bifragment_recovered"] += 1

                    resolved_size = res.detected_length or sig.min_header_len
                    # Compute SHA-256 (favor chunk-local slice when possible)
                    if reassembled_bytes:
                        sha256 = hashlib.sha256(reassembled_bytes).hexdigest()
                    else:
                        hash_len = min(resolved_size, 4 * 1024 * 1024)
                        if 0 <= chunk_rel and chunk_rel + hash_len <= len(chunk):
                            sample_to_hash = chunk[chunk_rel : chunk_rel + hash_len]
                        else:
                            sample_to_hash = self.media.read_at(hit_offset, hash_len)
                        sha256 = hashlib.sha256(sample_to_hash).hexdigest()

                    # Deduplicate against filesystem nodes
                    linked_id = None
                    if self.deduplicator:
                        linked_id = self.deduplicator.find_matching_node_id(sha256)
                        if linked_id:
                            self.metrics["duplicates_linked"] += 1

                    # Determine subtype/extension override from metadata if available
                    final_type = res.metadata.get("subtype", sig.name)
                    final_ext = final_type.lower() if final_type in ("DOCX", "XLSX", "PPTX") else sig.extension

                    artifact = CarvedArtifact(
                        offset=hit_offset,
                        size=resolved_size,
                        file_type=final_type,
                        extension=final_ext,
                        mime=sig.mime,
                        confidence=res.score,
                        sha256=sha256,
                        is_complete=res.complete,
                        is_corrupted=res.truncated or (res.score < 0.5),
                        corruption_reason=res.reason if (res.truncated or res.score < 0.5) else None,
                        linked_node_id=linked_id,
                        is_ambiguous=sig.is_ambiguous,
                        metadata=res.metadata,
                    )

                    seen_offsets.add(hit_offset)
                    self.metrics["artifacts_found"] += 1
                    if artifact.is_corrupted:
                        self.metrics["corrupted_detected"] += 1

                    yield artifact

                # Count only non-overlapping bytes to avoid inflating bytes_scanned metric
                self.metrics["bytes_scanned"] += max(0, len(chunk) - _MAGIC_OVERLAP)

                # Periodic progress callback
                if progress_callback:
                    scanned = self.metrics["bytes_scanned"]
                    pct = (scanned / total_scan_bytes * 100.0) if total_scan_bytes > 0 else 0.0
                    progress_callback({
                        "bytes_scanned": scanned,
                        "total_bytes": total_scan_bytes,
                        "progress_percent": round(pct, 2),
                        "current_offset": chunk_offset + len(chunk),
                        "current_lba": (chunk_offset + len(chunk)) // 512,
                        "artifacts_found": self.metrics["artifacts_found"],
                        "duplicates_linked": self.metrics["duplicates_linked"],
                    })

                # Checkpoint emission every 10s or 5000 sectors
                now = time.time()
                bytes_delta = self.metrics["bytes_scanned"] - last_checkpoint_bytes
                if (now - last_checkpoint_time >= checkpoint_interval_sec) or (bytes_delta >= checkpoint_interval_bytes) or self.pause_requested:
                    if checkpoint_callback:
                        checkpoint_callback({
                            "checkpoint_offset": chunk_offset + len(chunk),
                            "bytes_scanned": self.metrics["bytes_scanned"],
                            "artifacts_found": self.metrics["artifacts_found"],
                            "seen_offsets_count": len(seen_offsets),
                            "timestamp": now,
                        })
                    last_checkpoint_time = now
                    last_checkpoint_bytes = self.metrics["bytes_scanned"]

                    if self.pause_requested:
                        # Pause execution loop until resumed or stopped
                        while self.pause_requested and not self.stop_requested:
                            time.sleep(0.1)

