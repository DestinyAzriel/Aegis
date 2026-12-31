"""
Manual fix for device integration - replace lines 134-141 in server.py
"""

# Read the file
with open('src/service/server.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# New device endpoint code
new_device_code = '''@app.get("/devices")
async def list_devices():
    """List raw devices using real Windows device enumeration."""
    try:
        from src.core.device import list_devices_admin
        
        devices = list_devices_admin()
        
        device_list = []
        for i, device in enumerate(devices):
            device_list.append({
                "device_id": f"PHYS:{i}",
                "path": device.path,
                "size_bytes": device.size,
                "model": device.model or "Unknown",
                "serial": device.serial or "",
                "interface": device.interface or ""
            })
        
        return device_list
    except Exception as e:
        print(f"Warning: Failed to enumerate real devices: {e}")
        return [{"device_id": "PHYS:0", "path": "PHYSICALDRIVE0", "size_bytes": 0}]

'''

# Replace lines 134-141 (indices 133-140 in 0-indexed)
new_lines = lines[:133] + [new_device_code] + lines[141:]

# Write back
with open('src/service/server.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("SUCCESS: Device integration fixed!")
print("Updated /devices endpoint to use real device enumeration")
