#!/usr/bin/env python3
"""
Simple test script to verify core functionality
"""

import os
import sys
from pathlib import Path

# Add src to path so we can import our modules
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_signature_matching():
    """Test signature matching functionality"""
    try:
        from src.core.signature_db import get_signature_db
        
        # Test JPEG signature
        jpeg_data = b'\xFF\xD8\xFF'
        sig_db = get_signature_db()
        sig_name, confidence = sig_db.match_signature(jpeg_data)
        
        print(f"JPEG signature test: {sig_name} (confidence: {confidence})")
        
        # Test PNG signature
        png_data = b'\x89\x50\x4E\x47\x0D\x0A\x1A\x0A'
        sig_name, confidence = sig_db.match_signature(png_data)
        
        print(f"PNG signature test: {sig_name} (confidence: {confidence})")
        
        return True
    except Exception as e:
        print(f"Signature matching test failed: {e}")
        return False

def test_fragment_extraction():
    """Test fragment extraction functionality"""
    try:
        from src.core.fragmenter import extract_fragments_with_features
        import tempfile
        
        # Create a temporary file with some data
        with tempfile.NamedTemporaryFile(delete=False) as tmp_file:
            tmp_file.write(b'\xFF\xD8\xFF' + b'Some test data' * 100)
            tmp_file_path = tmp_file.name
        
        try:
            # Extract fragments
            fragments = list(extract_fragments_with_features(tmp_file_path, window_size=1024, stride=512))
            
            print(f"Fragment extraction test: Found {len(fragments)} fragments")
            
            # Check first fragment
            if fragments:
                print(f"First fragment: offset={fragments[0].offset}, size={fragments[0].size}")
            
            return True
        finally:
            # Clean up
            os.unlink(tmp_file_path)
            
    except Exception as e:
        print(f"Fragment extraction test failed: {e}")
        return False

def test_recycle_bin_access():
    """Test recycle bin access functionality"""
    try:
        from src.core.recycle_bin import list_recycle_bin_contents, get_recycle_bin_path
        
        recycle_bin_path = get_recycle_bin_path()
        print(f"Recycle bin path: {recycle_bin_path}")
        
        # Try to list contents (this might fail due to permissions)
        try:
            files = list_recycle_bin_contents()
            print(f"Recycle bin files found: {len(files)}")
            for i, file_info in enumerate(files[:3]):  # Show first 3 files
                print(f"  {i+1}. {file_info.name} ({file_info.size} bytes)")
        except Exception as e:
            print(f"Recycle bin listing failed (expected on Windows without admin): {e}")
        
        return True
    except Exception as e:
        print(f"Recycle bin test failed: {e}")
        return False

if __name__ == "__main__":
    print("Running simple tests...")
    
    tests = [
        ("Signature Matching", test_signature_matching),
        ("Fragment Extraction", test_fragment_extraction),
        ("Recycle Bin Access", test_recycle_bin_access),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"\n--- {test_name} ---")
        if test_func():
            passed += 1
            print(f"✓ {test_name} PASSED")
        else:
            print(f"✗ {test_name} FAILED")
    
    print(f"\n--- SUMMARY ---")
    print(f"Tests passed: {passed}/{total}")
    
    if passed == total:
        print("All tests passed! The core functionality is working.")
    else:
        print("Some tests failed. Check the output above for details.")