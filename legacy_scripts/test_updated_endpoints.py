"""
Comprehensive test of updated endpoints
"""

import requests
import json
from pathlib import Path

BASE_URL = "http://localhost:8002"

# Load auth token
def load_auth_token():
    token_file = Path.home() / ".aegis_token"
    if token_file.exists():
        with open(token_file, 'r') as f:
            return f.read().strip()
    return None

AUTH_TOKEN = load_auth_token()
HEADERS = {"X-Aegis-Token": AUTH_TOKEN} if AUTH_TOKEN else {}

print("=" * 70)
print("TESTING UPDATED ENDPOINTS")
print("=" * 70)

# Test 1: Device Enumeration
print("\n1. Testing /devices endpoint (Real Device Enumeration)")
print("-" * 70)
try:
    response = requests.get(f"{BASE_URL}/devices", headers=HEADERS)
    if response.status_code == 200:
        devices = response.json()
        print(f"SUCCESS: Found {len(devices)} device(s)\n")
        for device in devices:
            print(f"Device ID: {device['device_id']}")
            print(f"  Path: {device['path']}")
            print(f"  Size: {device.get('size_bytes', 0):,} bytes")
            print(f"  Model: {device.get('model', 'Unknown')}")
            print(f"  Serial: {device.get('serial', 'N/A')}")
            print(f"  Interface: {device.get('interface', 'N/A')}")
            print()
    else:
        print(f"ERROR: Status {response.status_code}")
        print(response.text)
except Exception as e:
    print(f"ERROR: {e}")

# Test 2: Partition Map
print("\n2. Testing /device/PHYS:0/partition_map (MBR/GPT Parsing)")
print("-" * 70)
try:
    response = requests.get(f"{BASE_URL}/device/PHYS:0/partition_map", headers=HEADERS)
    if response.status_code == 200:
        result = response.json()
        print(f"Partition Table Type: {result.get('type', 'Unknown')}\n")
        
        if 'error' in result:
            print(f"Note: {result['error']}")
        
        partitions = result.get('partitions', [])
        if partitions:
            print(f"Found {len(partitions)} partition(s):\n")
            for partition in partitions:
                print(f"Partition {partition['index']}:")
                print(f"  Type: {partition['type']}")
                print(f"  Start Sector: {partition['start_sector']:,}")
                print(f"  Size: {partition['size_human']}")
                if 'name' in partition and partition['name']:
                    print(f"  Name: {partition['name']}")
                if 'bootable' in partition and partition['bootable']:
                    print(f"  Bootable: Yes")
                print()
        else:
            print("No partitions found")
    elif response.status_code == 403:
        print("ERROR: Administrator privileges required")
        print("Please run as Administrator to read partition table")
    else:
        print(f"ERROR: Status {response.status_code}")
        print(response.text)
except Exception as e:
    print(f"ERROR: {e}")

print("=" * 70)
print("TEST COMPLETE")
print("=" * 70)
