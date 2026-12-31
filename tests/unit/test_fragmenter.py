"""
Unit tests for core fragmenter module
"""

import pytest
import tempfile
import os
from pathlib import Path
import sys

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from core.fragmenter import extract_fragments, calculate_entropy, extract_fragments_with_features

def test_extract_fragments():
    """Test fragment extraction."""
    # Create temporary file using a more Windows-friendly approach
    temp_dir = tempfile.mkdtemp()
    temp_file_path = os.path.join(temp_dir, "test_file.bin")
    
    try:
        # Write test data
        test_data = b"A" * 1000  # 1000 bytes of 'A'
        with open(temp_file_path, 'wb') as temp_file:
            temp_file.write(test_data)

        # Extract fragments
        fragments = list(extract_fragments(temp_file_path, window_size=100, stride=50))
        
        # Should have fragments
        assert len(fragments) > 0
        
        # Check first fragment
        first_fragment = fragments[0]
        assert first_fragment.offset == 0
        assert first_fragment.size == 100
        assert len(first_fragment.data_hash) == 64  # SHA256 hex digest
    finally:
        # Clean up
        try:
            os.remove(temp_file_path)
            os.rmdir(temp_dir)
        except:
            pass

def test_calculate_entropy():
    """Test entropy calculation."""
    # Test with uniform data (low entropy)
    uniform_data = b"A" * 100
    entropy = calculate_entropy(uniform_data)
    assert entropy >= 0.0
    assert entropy <= 1.0  # Normalized entropy should be between 0 and 1
    
    # Test with random data (high entropy)
    import random
    random_data = bytes(random.choices(range(256), k=1000))
    entropy = calculate_entropy(random_data)
    assert entropy >= 0.0
    assert entropy <= 1.0

def test_extract_fragments_with_features():
    """Test fragment extraction with features."""
    # Create temporary file using a more Windows-friendly approach
    temp_dir = tempfile.mkdtemp()
    temp_file_path = os.path.join(temp_dir, "test_file.bin")
    
    try:
        # Write test data
        test_data = b"Random data for testing fragment extraction with features" * 20
        with open(temp_file_path, 'wb') as temp_file:
            temp_file.write(test_data)

        # Extract fragments with features
        fragments = list(extract_fragments_with_features(temp_file_path, window_size=100, stride=50))
        
        # Should have fragments
        assert len(fragments) > 0
        
        # Check first fragment
        first_fragment = fragments[0]
        assert first_fragment.offset == 0
        assert first_fragment.size == 100
        assert len(first_fragment.data_hash) == 64  # SHA256 hex digest
        assert first_fragment.entropy is not None
        assert first_fragment.byte_histogram is not None
        assert len(first_fragment.byte_histogram) == 256  # Full histogram
    finally:
        # Clean up
        try:
            os.remove(temp_file_path)
            os.rmdir(temp_dir)
        except:
            pass