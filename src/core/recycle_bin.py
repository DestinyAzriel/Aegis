"""
Recycle Bin handling module
"""

import os
import struct
import sys
import logging
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional
from src.core.device import ImageInfo
import time

# Set up logging
logger = logging.getLogger(__name__)


def parse_recycle_bin_i_bytes(raw: bytes) -> Optional[Dict[str, Any]]:
    """
    Parse raw bytes of a Windows Recycle Bin ``$Ixxxxxx`` metadata file (v1 or v2).

    Returns ``{"size_bytes", "deleted_date", "original_path"}`` or ``None`` if invalid.
    """
    if len(raw) < 28:
        return None
    try:
        version, size_bytes, filetime = struct.unpack_from("<QQQ", raw, 0)
        unix_ts = max(0.0, (filetime - 116444736000000000) / 10_000_000.0)
        deleted_str = time.strftime("%d %b %Y", time.localtime(unix_ts)) if unix_ts > 0 else "Unknown"
        orig_path = ""
        if version == 1 and len(raw) >= 544:
            orig_path = raw[24:544].decode("utf-16-le", errors="ignore").split("\x00", 1)[0]
        elif version == 2 and len(raw) >= 28:
            (path_chars,) = struct.unpack_from("<I", raw, 24)
            end = min(len(raw), 28 + path_chars * 2)
            orig_path = raw[28:end].decode("utf-16-le", errors="ignore").split("\x00", 1)[0]
        if not orig_path:
            return None
        return {
            "size_bytes": int(size_bytes),
            "deleted_date": deleted_str,
            "original_path": orig_path,
        }
    except Exception:
        return None

def get_recycle_bin_path() -> str:
    """
    Get the path to the Windows Recycle Bin.
    
    Returns:
        Path to the Recycle Bin directory
    """
    if sys.platform != "win32":
        raise NotImplementedError("Recycle Bin access is only implemented for Windows")
    
    # On Windows, the Recycle Bin is typically at C:\$Recycle.Bin
    return "C:\\$Recycle.Bin"

def list_recycle_bin_contents(recycle_bin_path: Optional[str] = None) -> List[ImageInfo]:
    """
    List contents of the Recycle Bin.
    
    Args:
        recycle_bin_path: Path to Recycle Bin (uses default if None)
        
    Returns:
        List of ImageInfo objects representing files in the Recycle Bin
    """
    if recycle_bin_path is None:
        recycle_bin_path = get_recycle_bin_path()
    
    if not os.path.exists(recycle_bin_path):
        logger.warning(f"Recycle Bin not found at {recycle_bin_path}")
        return []
    
    # Get all subdirectories (one per user)
    recycle_bin = Path(recycle_bin_path)
    files = []
    
    # Iterate through user-specific recycle bins
    for user_dir in recycle_bin.iterdir():
        if user_dir.is_dir():
            # Iterate through files in each user's recycle bin
            for file_path in user_dir.iterdir():
                if file_path.is_file():
                    try:
                        stat = file_path.stat()
                        files.append(ImageInfo(
                            path=file_path,
                            size=stat.st_size,
                            name=file_path.name,
                            extension=file_path.suffix.lower(),
                            created_time=stat.st_ctime,
                            modified_time=stat.st_mtime
                        ))
                    except Exception as e:
                        # Skip files we can't access
                        logger.warning(f"Could not access file {file_path}: {e}")
                        continue
    
    return files

def stream_recycle_bin_chunks(recycle_bin_path: Optional[str] = None, chunk_size: int = 4096) -> Iterator[tuple]:
    """
    Stream chunks from all files in the Recycle Bin.
    
    Args:
        recycle_bin_path: Path to Recycle Bin (uses default if None)
        chunk_size: Size of each chunk in bytes
        
    Yields:
        Tuple of (file_path, offset, chunk_bytes)
    """
    if recycle_bin_path is None:
        recycle_bin_path = get_recycle_bin_path()
    
    if not os.path.exists(recycle_bin_path):
        logger.warning(f"Recycle Bin not found at {recycle_bin_path}")
        return
    
    # Get all subdirectories (one per user)
    recycle_bin = Path(recycle_bin_path)
    
    # Iterate through user-specific recycle bins
    for user_dir in recycle_bin.iterdir():
        if user_dir.is_dir():
            # Iterate through files in each user's recycle bin
            for file_path in user_dir.iterdir():
                if file_path.is_file():
                    try:
                        offset = 0
                        with open(file_path, 'rb') as f:
                            while True:
                                chunk = f.read(chunk_size)
                                if not chunk:
                                    break
                                yield (str(file_path), offset, chunk)
                                offset += len(chunk)
                    except Exception as e:
                        # Skip files we can't access
                        logger.warning(f"Could not read file {file_path}: {e}")
                        continue

def get_recycle_bin_size(recycle_bin_path: Optional[str] = None) -> int:
    """
    Get the total size of all files in the Recycle Bin.
    
    Args:
        recycle_bin_path: Path to Recycle Bin (uses default if None)
        
    Returns:
        Total size in bytes
    """
    files = list_recycle_bin_contents(recycle_bin_path)
    return sum(f.size for f in files)

if __name__ == "__main__":
    # Test the module
    try:
        print("Testing Recycle Bin module...")
        files = list_recycle_bin_contents()
        print(f"Found {len(files)} files in Recycle Bin")
        total_size = get_recycle_bin_size()
        print(f"Total size: {total_size} bytes ({total_size / 1024 / 1024:.2f} MB)")
    except Exception as e:
        print(f"Error: {e}")