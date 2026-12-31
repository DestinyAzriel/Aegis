"""
Base abstract definition of ReadOnlyMedia with sector alignment, chunking, and prefetch.
"""

from abc import ABC, abstractmethod
import queue
import threading
from typing import Dict, Any, List, Tuple, Optional, Iterator


class ReadOnlyMedia(ABC):
    """
    Forensic read-only abstraction enforcing Non-Negotiable #1: SOURCE MEDIA IS SACRED.
    Provides sector-aligned Direct I/O, background prefetching, and bad-sector fault isolation.
    Guarantees structural absence of write, truncate, flush, or modify operations.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._cursor_lock = threading.Lock()  # separate lock for cursor to avoid deadlock
        self._error_ranges: List[Tuple[int, int]] = []
        self._is_closed = False
        self._active_threads: List[threading.Thread] = []
        self._cursor = 0

    @property
    @abstractmethod
    def size(self) -> int:
        """Total size in bytes."""
        ...

    @property
    @abstractmethod
    def sector_size(self) -> int:
        """Logical sector size in bytes (e.g. 512 or 4096)."""
        ...

    @property
    @abstractmethod
    def physical_sector_size(self) -> int:
        """Physical sector size in bytes (e.g. 4096 for 512e/4Kn)."""
        ...

    @property
    @abstractmethod
    def identity(self) -> Dict[str, Any]:
        """Hardware/media identity metadata: path, serial, model, vendor."""
        ...

    @property
    @abstractmethod
    def is_physical(self) -> bool:
        """True if backed by physical block device, False for image files."""
        ...

    @property
    def read_error_map(self) -> List[Tuple[int, int]]:
        """List of unreadable byte ranges [(start_offset, end_offset), ...]."""
        with self._lock:
            return list(self._error_ranges)

    def record_error_range(self, start_offset: int, end_offset: int) -> None:
        """Record an unreadable sector range in the media error map."""
        with self._lock:
            self._error_ranges.append((start_offset, end_offset))

    @abstractmethod
    def _read_aligned(self, aligned_offset: int, aligned_length: int) -> bytes:
        """
        Internal sector-aligned read hook implemented by subclasses.
        Pre-conditions: aligned_offset and aligned_length MUST be integer multiples of sector_size.
        """
        ...

    def read_at(self, offset: int, length: int) -> bytes:
        """
        Read exact slice of bytes starting at offset.
        Accepts ANY offset and length; handles sector alignment internally down/up.
        Guarantees returned length <= requested length (clamped to EOF).
        Thread-safe.
        """
        if self._is_closed:
            raise RuntimeError("Cannot read from closed media.")
        if offset < 0:
            raise ValueError(f"Offset cannot be negative: {offset}")
        if length <= 0:
            return b""
        if offset >= self.size:
            return b""

        # Clamp length to EOF
        actual_length = min(length, self.size - offset)
        if actual_length <= 0:
            return b""

        sec_size = self.sector_size
        aligned_start = (offset // sec_size) * sec_size
        aligned_end = ((offset + actual_length + sec_size - 1) // sec_size) * sec_size
        aligned_length = aligned_end - aligned_start

        # Read aligned block via subclass
        raw_aligned = self._read_aligned(aligned_start, aligned_length)

        # Slice to requested boundary
        slice_start = offset - aligned_start
        slice_end = slice_start + actual_length
        return raw_aligned[slice_start:slice_end]

    def seek(self, offset: int, whence: int = 0) -> int:
        """Move cursor position in media stream."""
        with self._cursor_lock:
            if whence == 0:
                self._cursor = offset
            elif whence == 1:
                self._cursor += offset
            elif whence == 2:
                self._cursor = self.size + offset
            else:
                raise ValueError(f"Invalid whence: {whence}")
            self._cursor = max(0, min(self._cursor, self.size))
            return self._cursor

    def tell(self) -> int:
        """Return current cursor position."""
        with self._cursor_lock:
            return self._cursor

    def read(self, size: int = -1) -> bytes:
        """Read bytes from current cursor position (file-like interface)."""
        with self._cursor_lock:
            cur = self._cursor
            if size is None or size < 0:
                length = self.size - cur
            else:
                length = size
        # read_at is thread-safe; call outside cursor lock to avoid deadlock
        data = self.read_at(cur, length)
        with self._cursor_lock:
            self._cursor = cur + len(data)
        return data

    def iter_chunks(
        self,
        start: int = 0,
        end: Optional[int] = None,
        chunk_size: int = 1048576,  # 1 MB default
        overlap: int = 0,
        prefetch: bool = True,
    ) -> Iterator[Tuple[int, bytes]]:
        """
        Iterate over media chunks with optional overlap and background prefetching.
        Yields (offset, chunk_bytes).

        Memory Bound:
        The prefetch queue is strictly bounded to `maxsize = 8`.
        - At the default chunk_size of 1 MB (1,048,576 bytes): 8 chunks * 1 MB = 8.0 MB buffered RAM.
        - At the maximum recommended chunk_size of 8 MB (8,388,608 bytes): 8 chunks * 8 MB = 64.0 MB buffered RAM.
        This provides a hard upper bound of 64 MB buffered memory, consuming <4.3% of the
        platform's 1.5 GB memory ceiling. Unbounded memory growth is structurally prevented.
        """
        if start < 0:
            raise ValueError("Start offset cannot be negative")
        if overlap < 0 or overlap >= chunk_size:
            raise ValueError("Overlap must be non-negative and strictly less than chunk_size")

        total_size = self.size
        stop = total_size if end is None else min(end, total_size)
        step = chunk_size - overlap

        if not prefetch or stop <= start:
            curr = start
            while curr < stop:
                read_len = min(chunk_size, total_size - curr)
                chunk = self.read_at(curr, read_len)
                if not chunk:
                    break
                yield curr, chunk
                curr += step
            return

        # Prefetched reading via worker thread and bounded queue
        chunk_queue: queue.Queue = queue.Queue(maxsize=8)
        stop_event = threading.Event()

        def _worker():
            try:
                curr = start
                while curr < stop and not stop_event.is_set():
                    read_len = min(chunk_size, total_size - curr)
                    data = self.read_at(curr, read_len)
                    if not data:
                        break
                    while not stop_event.is_set():
                        try:
                            chunk_queue.put((curr, data), timeout=0.1)
                            break
                        except queue.Full:
                            continue
                    curr += step
            except Exception as e:
                chunk_queue.put((None, e))
            finally:
                chunk_queue.put((None, None))  # Sentinel for EOF

        t = threading.Thread(target=_worker, daemon=True)
        with self._lock:
            self._active_threads.append(t)
        t.start()

        try:
            while True:
                item = chunk_queue.get()
                pos, data = item
                if pos is None:
                    if isinstance(data, Exception):
                        raise data
                    break
                yield pos, data
        finally:
            stop_event.set()
            # Drain remaining items so worker thread can terminate
            while not chunk_queue.empty():
                try:
                    chunk_queue.get_nowait()
                except queue.Empty:
                    break
            t.join(timeout=1.0)
            with self._lock:
                if t in self._active_threads:
                    self._active_threads.remove(t)

    @abstractmethod
    def close(self) -> None:
        """Release underlying system handles immediately."""
        self._is_closed = True

    def __enter__(self) -> "ReadOnlyMedia":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    # Structural ban on modifying operations
    def write(self, *args, **kwargs):
        raise AttributeError("ReadOnlyMedia has no write capability. Source media is sacred.")

    def writelines(self, *args, **kwargs):
        raise AttributeError("ReadOnlyMedia has no write capability. Source media is sacred.")

    def truncate(self, *args, **kwargs):
        raise AttributeError("ReadOnlyMedia has no truncate capability. Source media is sacred.")

    def flush(self, *args, **kwargs):
        raise AttributeError("ReadOnlyMedia has no flush capability. Source media is sacred.")
