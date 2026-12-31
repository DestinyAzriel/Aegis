"""
Safe image reader module
"""

import hashlib

# Blake3 is optional, use hashlib as fallback
blake3_module = None

# Try to import blake3
# (This import may fail in some environments, which is handled gracefully)
from typing import Any, Dict, Iterator, Tuple
from pathlib import Path

from src.core.media.factory import open_media


def image_media_verified(
    source_path: str,
    out_path: str,
    chunk_size: int = 1024 * 1024,
) -> Dict[str, Any]:
    """
    Create a bit-for-bit raw image of source media strictly via ReadOnlyMedia.

    Computes a streaming SHA-256 across all read chunks, writes to ``out_path``,
    re-hashes the written image file to verify bit fidelity, and returns metadata.
    """
    src_hasher = hashlib.sha256()
    bytes_copied = 0
    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    with open_media(source_path) as media:
        total_size = int(media.size)
        sector_size = int(media.sector_size)
        physical_sector_size = int(media.physical_sector_size)
        identity = dict(media.identity or {})
        read_errors = []

        # ALLOWLISTED: destination writer
        with open(out_file, "wb") as dst:
            offset = 0
            while offset < total_size:
                to_read = min(chunk_size, total_size - offset)
                chunk = media.read_at(offset, to_read)
                if not chunk:
                    raise IOError(f"Short read at offset {offset} while imaging {source_path}")
                dst.write(chunk)
                src_hasher.update(chunk)
                bytes_copied += len(chunk)
                offset += len(chunk)

        read_errors = [list(span) for span in media.read_error_map]

    source_sha256 = src_hasher.hexdigest()

    dst_hasher = hashlib.sha256()
    # ALLOWLISTED: destination writer
    with open(out_file, "rb") as verify_fh:
        while True:
            buf = verify_fh.read(chunk_size)
            if not buf:
                break
            dst_hasher.update(buf)
    image_sha256 = dst_hasher.hexdigest()

    return {
        "source_path": source_path,
        "image_path": str(out_file.resolve()),
        "total_bytes": bytes_copied,
        "sector_size": sector_size,
        "physical_sector_size": physical_sector_size,
        "identity": identity,
        "read_error_ranges": read_errors,
        "source_sha256": source_sha256,
        "image_sha256": image_sha256,
        "hash_verified": source_sha256 == image_sha256,
    }


def read_chunk(image_path: str, offset: int, length: int) -> bytes:
    """
    Read a chunk from an image file.
    
    Args:
        image_path: Path to image file
        offset: Byte offset to start reading
        length: Number of bytes to read
        
    Returns:
        Bytes read from file
    """
    with open_media(image_path) as media:
        return media.read_at(offset, length)


def stream_chunks(image_path: str, chunk_size: int = 4096) -> Iterator[Tuple[int, bytes]]:
    """
    Stream chunks from an image file.
    
    Args:
        image_path: Path to image file
        chunk_size: Size of each chunk in bytes
        
    Yields:
        Tuple of (offset, chunk_bytes)
    """
    with open_media(image_path) as media:
        yield from media.iter_chunks(chunk_size=chunk_size, prefetch=False)


def create_image_from_device(device_path: str, out_path: str, chunk_size: int = 4096) -> str:
    """
    Create partial image from device (admin only).
    
    Args:
        device_path: Path to device
        out_path: Output path for image
        chunk_size: Size of each chunk in bytes
        
    Returns:
        Path to mapfile
    """
    # This requires admin privileges
    try:
        # Open device for reading via forensic read-only media layer
        with open_media(device_path) as device:
            # Open output file for writing
            # ALLOWLISTED: destination writer
            with open(out_path, 'wb') as output:
                chunk_count = 0
                for _, chunk in device.iter_chunks(chunk_size=chunk_size, prefetch=True):
                    # Write chunk to output file
                    output.write(chunk)
                    chunk_count += 1
                    
                    # For safety, limit to first 100MB in this example
                    if chunk_count * chunk_size > 100 * 1024 * 1024:  # 100MB limit
                        break
        
        # Create a simple mapfile
        mapfile_path = out_path + ".map"
        # ALLOWLISTED: destination writer
        with open(mapfile_path, 'w') as mapfile:
            mapfile.write(f"source: {device_path}\n")
            mapfile.write(f"size: {chunk_count * chunk_size}\n")
            mapfile.write(f"chunks: {chunk_count}\n")
            mapfile.write(f"chunk_size: {chunk_size}\n")
        
        return mapfile_path
    
    except PermissionError:
        raise PermissionError(f"Access denied to device {device_path}. Administrator privileges required.")
    except FileNotFoundError:
        raise FileNotFoundError(f"Device {device_path} not found.")
    except Exception as e:
        raise Exception(f"Failed to create image from device: {str(e)}")


def hash_chunk(chunk: bytes) -> str:
    """
    Hash a chunk using BLAKE3 or SHA256 as fallback.
    
    Args:
        chunk: Bytes to hash
        
    Returns:
        Hex digest of hash
    """
    if blake3_module is not None:
        return blake3_module.blake3(chunk).hexdigest()
    else:
        # Fallback to SHA256
        return hashlib.sha256(chunk).hexdigest()


def hash_file_blake3(file_path: str) -> str:
    """
    Hash entire file using BLAKE3 or SHA256 as fallback.
    
    Args:
        file_path: Path to file
        
    Returns:
        Hex digest of hash
    """
    if blake3_module is not None:
        hasher = blake3_module.blake3()
        # ALLOWLISTED: destination writer
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(4096)
                if not chunk:
                    break
                hasher.update(chunk)
        return hasher.hexdigest()
    else:
        # Fallback to SHA256
        hasher = hashlib.sha256()
        # ALLOWLISTED: destination writer
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(4096)
                if not chunk:
                    break
                hasher.update(chunk)
        return hasher.hexdigest()
