#!/usr/bin/env python3
"""
Test script for file repairers
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.core.repairers.repairer_factory import repair_file

def test_repairers():
    """Test the file repairers."""
    print("Testing file repairers...")
    
    # Test JPEG repairer
    print("\n1. Testing JPEG repairer:")
    corrupted_jpeg = b'Test data without JPEG header'
    repaired_jpeg = repair_file(corrupted_jpeg, 'jpeg')
    if repaired_jpeg is not None:
        print(f"   Original: {corrupted_jpeg[:30]}")
        print(f"   Repaired: {repaired_jpeg[:30]}")
        jpeg_sig = b'\xFF\xD8\xFF'
        print(f"   Starts with JPEG signature: {repaired_jpeg.startswith(jpeg_sig)}")
    else:
        print("   Repair failed")
    
    # Test PNG repairer
    print("\n2. Testing PNG repairer:")
    corrupted_png = b'Test data without PNG header'
    repaired_png = repair_file(corrupted_png, 'png')
    if repaired_png is not None:
        print(f"   Original: {corrupted_png[:30]}")
        print(f"   Repaired: {repaired_png[:30]}")
        png_sig = b'\x89PNG\r\n\x1a\n'
        print(f"   Starts with PNG signature: {repaired_png.startswith(png_sig)}")
    else:
        print("   Repair failed")
    
    # Test DOCX repairer
    print("\n3. Testing DOCX repairer:")
    corrupted_docx = b'Test data without DOCX header'
    repaired_docx = repair_file(corrupted_docx, 'docx')
    if repaired_docx is not None:
        print(f"   Original: {corrupted_docx[:30]}")
        print(f"   Repaired: {repaired_docx[:30]}")
        print(f"   Starts with PK signature: {repaired_docx.startswith(b'PK')}")
    else:
        print("   Repair failed")
    
    # Test SQLite repairer
    print("\n4. Testing SQLite repairer:")
    corrupted_sqlite = b'Test data without SQLite header'
    repaired_sqlite = repair_file(corrupted_sqlite, 'sqlite')
    if repaired_sqlite is not None:
        print(f"   Original: {corrupted_sqlite[:30]}")
        print(f"   Repaired: {repaired_sqlite[:30]}")
        sqlite_sig = b'SQLite format 3\x00'
        print(f"   Starts with SQLite signature: {repaired_sqlite.startswith(sqlite_sig)}")
    else:
        print("   Repair failed")

if __name__ == "__main__":
    test_repairers()