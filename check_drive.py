import os
import sys

drive_path = r"\\.\PhysicalDrive0"
try:
    exists = os.path.exists(drive_path)
    print(f"Exists: {exists}")
    
    with open(drive_path, "rb") as f:
        data = f.read(512)
        print(f"Read success: {len(data)} bytes")
except Exception as e:
    print(f"Error: {e}")
