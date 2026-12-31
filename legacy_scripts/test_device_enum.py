"""
Quick test to verify real device enumeration works
"""

from src.core.device import list_devices_admin

print("Testing real device enumeration...")
print("=" * 60)

try:
    devices = list_devices_admin()
    
    if not devices:
        print("WARNING: No devices found")
    else:
        print(f"SUCCESS: Found {len(devices)} device(s):\n")
        
        for i, device in enumerate(devices):
            print(f"Device {i}:")
            print(f"  Path: {device.path}")
            print(f"  Size: {device.size:,} bytes ({device.size / (1024**3):.2f} GB)")
            print(f"  Model: {device.model or 'Unknown'}")
            print(f"  Serial: {device.serial or 'N/A'}")
            print(f"  Interface: {device.interface or 'N/A'}")
            print()
    
    print("=" * 60)
    print("SUCCESS: Device enumeration working!")
    
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
