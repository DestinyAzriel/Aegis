"""
Multiprocessing parallel worker pool for forensic carving.
Distributes block ranges across worker processes, each with independent ReadOnlyMedia handles.
Provides ordered merging, bounded memory consumption, and cooperative cancel/pause support.
"""

import os
import time
import hashlib
import multiprocessing as mp
from typing import List, Tuple, Dict, Any, Optional, Generator, Callable, Set

from src.core.media.factory import open_media
from src.core.carving.model import CarvedArtifact, ValidationResult
from src.core.carving.signatures import FileSignature, get_all_signatures
from src.core.carving.matcher import MultiPatternMatcher
from src.core.carving.deduplication import CarvingDeduplicator
from src.core.carving.unallocated_map import compute_carving_ranges, CarvingMode


def _worker_process_slice(
    device_path: str,
    slice_start: int,
    slice_end: int,
    chunk_size: int = 64 * 1024,
) -> List[Dict[str, Any]]:
    """
    Worker task: opens independent ReadOnlyMedia, scans its slice range,
    validates candidate hits structurally, and returns serialized CarvedArtifact dicts.

    ``slice_end`` is extended by SLICE_OVERLAP bytes so that file signatures
    whose magic bytes straddle the slice boundary are captured.  The ordered-merge
    stage in ParallelCarvingEngine deduplicates artifacts that may appear in two
    adjacent slices.
    """
    # 32-byte read-ahead past slice_end so magic bytes split across the boundary
    # (max magic length is 16 bytes; 32 gives a safe margin) are matched.
    SLICE_OVERLAP = 32
    artifacts_data: List[Dict[str, Any]] = []
    seen_offsets: Set[int] = set()

    matcher = MultiPatternMatcher()

    with open_media(device_path) as media:
        extended_end = min(slice_end + SLICE_OVERLAP, media.size)
        for chunk_offset, chunk in media.iter_chunks(
            start=slice_start,
            end=extended_end,
            chunk_size=chunk_size,
            overlap=SLICE_OVERLAP,  # intra-chunk overlap for signatures split across chunks
            prefetch=False,  # Single-threaded chunk read in worker
        ):
            for hit_offset, sig in matcher.match_chunk(chunk, chunk_offset):
                # Only yield artifacts whose headers START within [slice_start, slice_end).
                # Artifacts whose header starts in the extended zone will be picked up
                # by the adjacent slice's worker; this guarantees no gaps while
                # the deduplication pass removes any duplicates at exact boundaries.
                if hit_offset < slice_start or hit_offset >= slice_end:
                    continue
                if hit_offset in seen_offsets:
                    continue
                if hit_offset < 0 or hit_offset >= media.size:
                    continue

                header_len = max(sig.min_header_len, 4096)
                chunk_rel = hit_offset - chunk_offset
                if 0 <= chunk_rel and chunk_rel + header_len <= len(chunk):
                    header_bytes = chunk[chunk_rel : chunk_rel + header_len]
                else:
                    header_bytes = media.read_at(hit_offset, header_len)
                if not header_bytes:
                    continue

                if sig.validator:
                    res = sig.validator(header_bytes, media, hit_offset, sig.max_size)
                else:
                    res = ValidationResult(
                        score=sig.base_confidence,
                        complete=True,
                        truncated=False,
                        reason="Signature matched",
                        detected_length=sig.min_header_len,
                    )

                if res.score < 0.2:
                    continue

                resolved_size = res.detected_length or sig.min_header_len
                hash_len = min(resolved_size, 4 * 1024 * 1024)
                if 0 <= chunk_rel and chunk_rel + hash_len <= len(chunk):
                    sample_to_hash = chunk[chunk_rel : chunk_rel + hash_len]
                else:
                    sample_to_hash = media.read_at(hit_offset, hash_len)
                sha256 = hashlib.sha256(sample_to_hash).hexdigest()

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
                    is_ambiguous=sig.is_ambiguous,
                    metadata=res.metadata,
                )

                seen_offsets.add(hit_offset)
                artifacts_data.append(artifact.to_dict())

    return artifacts_data


class ParallelCarvingEngine:
    """
    Coordinates multi-process carving across CPU cores with ordered merge,
    bounded queue capacity, and pause/cancellation hooks.
    """

    def __init__(
        self,
        device_path: str,
        num_workers: Optional[int] = None,
        slice_size_bytes: int = 4 * 1024 * 1024,  # 4 MB slice per worker task
        chunk_size: int = 64 * 1024,
        deduplicator: Optional[CarvingDeduplicator] = None,
    ):
        self.device_path = device_path
        self.num_workers = num_workers or max(1, os.cpu_count() or 2)
        self.slice_size_bytes = slice_size_bytes
        self.chunk_size = chunk_size
        self.deduplicator = deduplicator
        self.stop_requested = False
        self.pause_requested = False

        self.metrics = {
            "bytes_scanned": 0,
            "artifacts_found": 0,
            "duplicates_linked": 0,
        }

    def request_stop(self) -> None:
        self.stop_requested = True

    def request_pause(self) -> None:
        self.pause_requested = True

    def resume(self) -> None:
        self.pause_requested = False

    def carve(
        self,
        ranges: Optional[List[Tuple[int, int]]] = None,
        start_resume_offset: int = 0,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        checkpoint_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Generator[CarvedArtifact, None, None]:
        """
        Execute parallel multi-process carving across ranges.
        Yields CarvedArtifact instances in deterministic ascending offset order.
        """
        with open_media(self.device_path) as media:
            total_media_size = media.size

        if not ranges:
            ranges = [(0, total_media_size)]

        # Partition ranges into discrete work slices
        slices: List[Tuple[int, int]] = []
        for span_start, span_len in ranges:
            span_end = span_start + span_len
            curr = max(span_start, start_resume_offset)
            while curr < span_end:
                nxt = min(curr + self.slice_size_bytes, span_end)
                slices.append((curr, nxt))
                curr = nxt

        if not slices:
            return

        total_scan_bytes = sum(s[1] - s[0] for s in slices)
        last_checkpoint_time = time.time()
        last_checkpoint_bytes = 0

        # Execute using multiprocessing Pool with bounded chunksize
        ctx = mp.get_context("spawn")
        pool = ctx.Pool(processes=self.num_workers)

        # Global deduplication: a file header at the slice boundary may be reported
        # by both adjacent workers (the left worker via its SLICE_OVERLAP read-ahead
        # and the right worker via its normal scan).  Deduplicate by absolute offset
        # across the full merged stream.
        global_seen_offsets: Set[int] = set()

        try:
            # Map work tasks asynchronously
            async_results = [
                (s_start, s_end, pool.apply_async(_worker_process_slice, (self.device_path, s_start, s_end, self.chunk_size)))
                for s_start, s_end in slices
            ]

            for s_start, s_end, res in async_results:
                if self.stop_requested:
                    pool.terminate()
                    break

                # Handle pause
                while self.pause_requested and not self.stop_requested:
                    time.sleep(0.1)

                worker_artifacts = res.get()  # Block for this ordered slice
                slice_bytes = s_end - s_start
                self.metrics["bytes_scanned"] += slice_bytes

                # Process slice artifacts in order
                worker_artifacts.sort(key=lambda a: a["offset"])
                for a_dict in worker_artifacts:
                    # Cross-slice deduplication: boundary files may be reported by
                    # adjacent workers; skip if already emitted.
                    if a_dict["offset"] in global_seen_offsets:
                        continue
                    global_seen_offsets.add(a_dict["offset"])

                    if self.deduplicator:
                        linked_id = self.deduplicator.find_matching_node_id(a_dict["sha256"])
                        if linked_id:
                            a_dict["linked_node_id"] = linked_id
                            self.metrics["duplicates_linked"] += 1

                    self.metrics["artifacts_found"] += 1
                    artifact = CarvedArtifact(**a_dict)
                    yield artifact

                # Progress reporting
                if progress_callback:
                    scanned = self.metrics["bytes_scanned"]
                    pct = (scanned / total_scan_bytes * 100.0) if total_scan_bytes > 0 else 0.0
                    progress_callback({
                        "bytes_scanned": scanned,
                        "total_bytes": total_scan_bytes,
                        "progress_percent": round(pct, 2),
                        "current_offset": s_end,
                        "artifacts_found": self.metrics["artifacts_found"],
                    })

                # Checkpoint persistence callback
                now = time.time()
                bytes_delta = self.metrics["bytes_scanned"] - last_checkpoint_bytes
                if (now - last_checkpoint_time >= 10.0) or (bytes_delta >= 2500000) or self.pause_requested:
                    if checkpoint_callback:
                        checkpoint_callback({
                            "checkpoint_offset": s_end,
                            "bytes_scanned": self.metrics["bytes_scanned"],
                            "artifacts_found": self.metrics["artifacts_found"],
                            "timestamp": now,
                        })
                    last_checkpoint_time = now
                    last_checkpoint_bytes = self.metrics["bytes_scanned"]

        finally:
            if self.stop_requested:
                try:
                    pool.terminate()
                except Exception:
                    pass
            else:
                try:
                    pool.close()
                except Exception:
                    pass
            pool.join()

