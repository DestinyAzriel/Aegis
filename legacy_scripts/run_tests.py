#!/usr/bin/env python3

"""
Test runner script
"""

import subprocess
import sys
import os

def run_tests():
    """Run all tests."""
    print("Running unit tests...")
    result = subprocess.run([sys.executable, "-m", "pytest", "tests/unit", "-v"])
    
    if result.returncode != 0:
        print("Unit tests failed!")
        return result.returncode
    
    print("Running integration tests...")
    result = subprocess.run([sys.executable, "-m", "pytest", "tests/integration", "-v"])
    
    if result.returncode != 0:
        print("Integration tests failed!")
        return result.returncode
    
    print("All tests passed!")
    return 0

if __name__ == "__main__":
    sys.exit(run_tests())