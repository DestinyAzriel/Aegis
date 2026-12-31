"""
Unit tests for core device module
"""

import pytest
import tempfile
import os
from pathlib import Path
from src.core.device import list_images, ImageInfo

def test_list_images():
    """Test listing images in a folder."""
    # Create temporary directory
    with tempfile.TemporaryDirectory() as temp_dir:
        # Create test files
        img_file = Path(temp_dir) / "test.img"
        img_file.write_bytes(b"test data")
        
        txt_file = Path(temp_dir) / "test.txt"
        txt_file.write_bytes(b"test data")
        
        # Test listing images
        images = list_images(temp_dir)
        
        # Should find only the .img file
        assert len(images) == 1
        assert isinstance(images[0], ImageInfo)
        assert images[0].name == "test.img"
        assert images[0].extension == ".img"

def test_list_images_nonexistent_folder():
    """Test listing images in nonexistent folder."""
    with pytest.raises(FileNotFoundError):
        list_images("/nonexistent/folder")