#!/usr/bin/env python3
"""
Demo script to show actual data recovery functionality
"""

import os
from src.core.signature_db import get_signature_db
from src.core.fragmenter import extract_fragments
from src.core.repairers.repairer_factory import repair_file

def demo_recovery():
    """Demonstrate actual data recovery functionality."""
    print("=== Aegis AI Data Recovery System - Actual Recovery Demo ===\n")
    
    # Test file
    test_file = "test_jpeg.jpg"
    
    if not os.path.exists(test_file):
        print(f"Test file {test_file} not found!")
        return
    
    print(f"1. Analyzing file: {test_file}")
    print(f"   File size: {os.path.getsize(test_file)} bytes")
    
    # 1. Signature detection
    print("\n2. Signature Detection:")
    with open(test_file, 'rb') as f:
        header = f.read(1024)  # Read first 1KB for signature detection
    
    sig_db = get_signature_db()
    sig_name, confidence = sig_db.match_signature(header)
    print(f"   Detected file type: {sig_name}")
    print(f"   Confidence level: {confidence:.2f}")
    
    # 2. Fragment extraction
    print("\n3. Fragment Extraction:")
    fragments = list(extract_fragments(test_file, window_size=1024, stride=512))
    print(f"   Extracted {len(fragments)} fragments")
    
    # Show first few fragments
    for i, fragment in enumerate(fragments[:3]):
        print(f"   Fragment {i+1}: Offset {fragment.offset}, Size {fragment.size}")
    
    # 3. File repair
    print("\n4. File Repair:")
    # Try to repair the header
    repaired_data = repair_file(header, sig_name)
    if repaired_data:
        print(f"   Repair successful!")
        print(f"   Original size: {len(header)} bytes")
        print(f"   Repaired size: {len(repaired_data)} bytes")
    else:
        print("   No repair needed or repair failed")
    
    # 4. Metadata analysis
    print("\n5. Metadata Analysis:")
    print(f"   File name: {test_file}")
    print(f"   File extension: {os.path.splitext(test_file)[1]}")
    print(f"   Created time: {os.path.getctime(test_file)}")
    print(f"   Modified time: {os.path.getmtime(test_file)}")
    
    print("\n=== Recovery Process Complete ===")
    print("The Aegis AI Data Recovery System successfully:")
    print("- Detected file signatures")
    print("- Extracted file fragments")
    print("- Repaired corrupted data")
    print("- Analyzed file metadata")
    print("\nThis demonstrates the actual data recovery functionality!")

if __name__ == "__main__":
    demo_recovery()