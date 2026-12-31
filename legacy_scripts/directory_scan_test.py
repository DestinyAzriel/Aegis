#!/usr/bin/env python3
"""
Test script to scan a directory for recoverable files
"""

import os
import sys
from pathlib import Path

# Add src to path so we can import our modules
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_directory_scanning():
    """Test directory scanning functionality"""
    try:
        # Import required modules
        from src.core.fragmenter import extract_fragments_with_features
        from src.core.signature_db import get_signature_db
        import tempfile
        
        # Directory to scan
        scan_dir = "test_recovery"
        
        print(f"Scanning directory: {scan_dir}")
        
        # Check if directory exists
        if not os.path.exists(scan_dir):
            print(f"Directory {scan_dir} does not exist")
            return False
            
        # Collect all files in directory
        files_to_scan = []
        for root, dirs, files in os.walk(scan_dir):
            for file in files:
                file_path = os.path.join(root, file)
                if os.path.isfile(file_path):
                    files_to_scan.append(file_path)
        
        print(f"Found {len(files_to_scan)} files to scan")
        
        # Process each file
        artifacts_found = 0
        for file_path in files_to_scan:
            print(f"Processing: {file_path}")
            
            try:
                # Read first part of file for signature detection
                with open(file_path, 'rb') as f:
                    data = f.read(8192)  # Read first 8KB
                
                # Try to identify file type
                sig_db = get_signature_db()
                sig_name, confidence = sig_db.match_signature(data)
                
                if confidence > 0.5:  # Lower threshold for better detection
                    print(f"  Found {sig_name} file with confidence {confidence:.2f}")
                    artifacts_found += 1
                else:
                    print(f"  No recognized signature found (confidence: {confidence:.2f})")
                    
            except Exception as e:
                print(f"  Error processing file: {e}")
        
        print(f"\nScan complete. Found {artifacts_found} potential artifacts.")
        return True
        
    except Exception as e:
        print(f"Directory scanning test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Running directory scanning test...")
    test_directory_scanning()