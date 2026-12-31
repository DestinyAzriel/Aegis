"""
Test MBR/GPT partition parsing
"""

from src.core.partition import get_partition_map, parse_mbr, parse_gpt
import sys

print("=" * 70)
print("MBR/GPT PARTITION PARSER TEST")
print("=" * 70)

# Test with PhysicalDrive0
device_path = "\\\\.\\PHYSICALDRIVE0"

print(f"\nTesting partition parsing for: {device_path}")
print("-" * 70)

try:
    result = get_partition_map(device_path)
    
    print(f"\nPartition Table Type: {result['type']}")
    
    if 'error' in result:
        print(f"ERROR: {result['error']}")
    
    if result['partitions']:
        print(f"\nFound {len(result['partitions'])} partition(s):\n")
        
        for partition in result['partitions']:
            print(f"Partition {partition['index']}:")
            print(f"  Type: {partition['type']}")
            print(f"  Start Sector: {partition['start_sector']:,}")
            print(f"  Size: {partition['size_human']}")
            
            if 'bootable' in partition and partition['bootable']:
                print(f"  Bootable: Yes")
            
            if 'name' in partition and partition['name']:
                print(f"  Name: {partition['name']}")
            
            if 'guid' in partition and partition['guid']:
                print(f"  GUID: {partition['guid']}")
            
            print()
    else:
        print("\nNo partitions found")
    
    print("=" * 70)
    print("SUCCESS: Partition parsing working!")
    
except PermissionError:
    print("\nERROR: Administrator privileges required")
    print("Please run this script as Administrator")
    sys.exit(1)
    
except Exception as e:
    print(f"\nERROR: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
