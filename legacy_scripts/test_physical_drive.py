#!/usr/bin/env python3
"""
Test script to create an image from a physical drive
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.core.reader import create_image_from_device

def test_physical_drive():
    """Test creating an image from a physical drive."""
    print("Creating image from physical drive...")
    try:
        mapfile = create_image_from_device('\\\\.\\PHYSICALDRIVE0', 'physical_drive_test.img', 4096)
        print(f"Image created: {mapfile}")
        return True
    except PermissionError as e:
        print(f"Permission denied (requires admin): {e}")
        return False
    except Exception as e:
        print(f"Error: {e}")
        return False

if __name__ == "__main__":
    test_physical_drive()