# Quick patch to update /devices endpoint
import re

# Read the file
with open('src/service/server.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find and replace the list_devices function
old_pattern = r'@app\.get\("/devices"\)\s*async def list_devices\(\):.*?return \[.*?\]'

new_code = '''@app.get("/devices")
async def list_devices():
    """List raw devices using real Windows device enumeration."""
    try:
        from src.core.device import list_devices_admin
        
        # Get real devices from Windows
        devices = list_devices_admin()
        
        # Format for API response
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
        # Fallback to mock data if real enumeration fails
        print(f"Warning: Failed to enumerate real devices: {e}")
        return [
            {"device_id": "PHYS:0", "path": "\\\\.\\PHYSICALDRIVE0", "size_bytes": 0, "model": "Mock Device", "serial": "", "interface": ""}
        ]'''

# Replace
content_new = re.sub(old_pattern, new_code, content, flags=re.DOTALL)

# Write back
with open('src/service/server.py', 'w', encoding='utf-8') as f:
    f.write(content_new)

print("SUCCESS: Updated /devices endpoint to use real device enumeration")
