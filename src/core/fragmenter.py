"""
Fragment extraction module
"""

from typing import Iterator, Tuple, Optional, List
from pathlib import Path
from pydantic import BaseModel
import hashlib
import concurrent.futures
import os

from src.core.media.factory import open_media


class Fragment(BaseModel):
    """A fragment extracted from an image."""
    offset: int
    size: int
    data_hash: str
    entropy: Optional[float] = None
    byte_histogram: Optional[list] = None
    magic_signature: Optional[str] = None


def extract_fragments(
    image_path: str, 
    window_size: int = 4096, 
    stride: int = 1024,
    deep_scan: bool = False
) -> Iterator[Fragment]:
    """
    Extract fragments using sliding window approach.
    
    Args:
        image_path: Path to image file
        window_size: Size of sliding window in bytes
        stride: Stride between windows in bytes
        deep_scan: Enable deep scanning with overlapping windows and smaller strides
        
    Yields:
        Fragment objects
    """
    # Adjust parameters for deep scan mode
    if deep_scan:
        window_size = max(512, window_size // 8)
        stride = max(64, stride // 16)
    
    with open_media(image_path) as media:
        file_size = media.size
        for offset in range(0, file_size - window_size + 1, stride):
            data = media.read_at(offset, window_size)
            if not data:
                break
            
            data_hash = hashlib.sha256(data).hexdigest()
            fragment = Fragment(
                offset=offset,
                size=len(data),
                data_hash=data_hash
            )
            yield fragment


def extract_fragments_with_features(
    image_path: str,
    window_size: int = 4096,
    stride: int = 1024,
    deep_scan: bool = False,
    parallel: bool = False
) -> Iterator[Fragment]:
    """
    Extract fragments with basic features.
    
    Args:
        image_path: Path to image file
        window_size: Size of sliding window in bytes
        stride: Stride between windows in bytes
        deep_scan: Enable deep scanning with overlapping windows and smaller strides
        parallel: Enable parallel processing for feature extraction
        
    Yields:
        Fragment objects with features
    """
    if deep_scan:
        window_size = max(512, window_size // 8)
        stride = max(64, stride // 16)
    
    with open_media(image_path) as media:
        file_size = media.size
        
        if parallel and file_size > 1024 * 1024:
            num_workers = min(4, os.cpu_count() or 1)
            segment_size = file_size // num_workers
            
            def process_segment(start_offset: int, end_offset: int) -> List[Fragment]:
                fragments = []
                for offset in range(start_offset, min(end_offset, file_size - window_size + 1), stride):
                    data = media.read_at(offset, window_size)
                    if not data:
                        break
                    
                    data_hash = hashlib.sha256(data).hexdigest()
                    entropy = calculate_entropy(data)
                    histogram = calculate_byte_histogram(data)
                    
                    fragment = Fragment(
                        offset=offset,
                        size=len(data),
                        data_hash=data_hash,
                        entropy=entropy,
                        byte_histogram=list(histogram) if not isinstance(histogram, list) else histogram
                    )
                    fragments.append(fragment)
                return fragments
            
            segments = []
            for i in range(num_workers):
                start_offset = i * segment_size
                end_offset = min((i + 1) * segment_size + window_size, file_size)
                segments.append((start_offset, end_offset))
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=num_workers) as executor:
                futures = [executor.submit(process_segment, start, end) for start, end in segments]
                for future in concurrent.futures.as_completed(futures):
                    for fragment in future.result():
                        yield fragment
        else:
            for offset in range(0, file_size - window_size + 1, stride):
                data = media.read_at(offset, window_size)
                if not data:
                    break
                
                data_hash = hashlib.sha256(data).hexdigest()
                entropy = calculate_entropy(data)
                histogram = calculate_byte_histogram(data)
                
                fragment = Fragment(
                    offset=offset,
                    size=len(data),
                    data_hash=data_hash,
                    entropy=entropy,
                    byte_histogram=list(histogram) if not isinstance(histogram, list) else histogram
                )
                yield fragment


def calculate_entropy(data: bytes) -> float:
    """
    Calculate entropy of byte data.
    
    Args:
        data: Byte data
        
    Returns:
        Entropy value
    """
    if not data:
        return 0.0
    
    if len(set(data)) == 1:
        return 0.0
    
    try:
        import numpy as np
        byte_array = np.frombuffer(data, dtype=np.uint8)
        histogram, _ = np.histogram(byte_array, bins=256, range=(0, 255), density=True)
        histogram = histogram[histogram > 0]
        if len(histogram) == 0:
            return 0.0
        entropy = -np.sum(histogram * np.log2(histogram)) / 8.0
        return max(0.0, float(entropy))
    except Exception:
        return 0.0


def calculate_byte_histogram(data: bytes) -> list:
    """
    Calculate byte histogram.
    
    Args:
        data: Byte data
        
    Returns:
        List of 256 values representing histogram
    """
    if not data:
        return [0] * 256
        
    try:
        import numpy as np
        byte_array = np.frombuffer(data, dtype=np.uint8)
        histogram, _ = np.histogram(byte_array, bins=256, range=(0, 255))
        return histogram.tolist()
    except Exception:
        hist = [0] * 256
        for byte_val in data:
            hist[byte_val] += 1
        return hist
