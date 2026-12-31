#!/usr/bin/env python3

"""
Main entry point for Aegis Recover
"""

import sys
import os

# Add src to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.cli.main import app

if __name__ == "__main__":
    app()