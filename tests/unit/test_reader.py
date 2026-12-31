"""
Unit tests for core reader module
"""

import pytest
import tempfile
import os
from pathlib import Path
import sys

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from core.reader import read_chunk, stream_chunks, hash_file_blake3

def test_read_chunk():
    """Test reading a chunk from a file."""
    # Create temporary file using a more Windows-friendly approach
    temp_dir = tempfile.mkdtemp()
    temp_file_path = os.path.join(temp_dir, "test_file.bin")
    
    try:
        # Write test data
        test_data = b"Hello, World! This is test data for chunk reading."
        with open(temp_file_path, 'wb') as temp_file:
            temp_file.write(test_data)

        # Read chunk
        chunk = read_chunk(temp_file_path, 0, 5)
        assert chunk == b"Hello"
        
        # Read another chunk
        chunk = read_chunk(temp_file_path, 7, 5)
        assert chunk == b"World"
    finally:
        # Clean up
        try:
            os.remove(temp_file_path)
            os.rmdir(temp_dir)
        except:
            pass

def test_stream_chunks():
    """Test streaming chunks from a file."""
    # Create temporary file using a more Windows-friendly approach
    temp_dir = tempfile.mkdtemp()
    temp_file_path = os.path.join(temp_dir, "test_file.bin")
    
    try:
        # Write test data
        test_data = b"Chunk1Chunk2Chunk3Chunk4"  # 24 bytes
        with open(temp_file_path, 'wb') as temp_file:
            temp_file.write(test_data)

        # Stream chunks
        chunks = list(stream_chunks(temp_file_path, chunk_size=6))
        
        # Should have 4 chunks
        assert len(chunks) == 4
        
        # Check chunks
        assert chunks[0] == (0, b"Chunk1")
        assert chunks[1] == (6, b"Chunk2")
        assert chunks[2] == (12, b"Chunk3")
        assert chunks[3] == (18, b"Chunk4")
    finally:
        # Clean up
        try:
            os.remove(temp_file_path)
            os.rmdir(temp_dir)
        except:
            pass

def test_hash_file_blake3():
    """Test hashing an entire file."""
    # Create temporary file using a more Windows-friendly approach
    temp_dir = tempfile.mkdtemp()
    temp_file_path = os.path.join(temp_dir, "test_file.bin")
    
    try:
        # Write test data
        test_data = b"test data for file hashing"
        with open(temp_file_path, 'wb') as temp_file:
            temp_file.write(test_data)

        # Hash file
        hash_result = hash_file_blake3(temp_file_path)
        assert isinstance(hash_result, str)
        assert len(hash_result) == 64  # SHA256 hex digest
    finally:
        # Clean up
        try:
            os.remove(temp_file_path)
            os.rmdir(temp_dir)
        except:
            pass