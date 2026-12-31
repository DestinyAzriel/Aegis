import requests
import json

try:
    response = requests.get('http://localhost:8002/system/stats')
    if response.status_code == 200:
        data = response.json()
        print("✅ System Stats Retrieved Successfully!\n")
        print(f"System Health: {data.get('health')} (now calculated from CPU/Memory)")
        print(f"Protected Drives: {data.get('protected_drives')}")
        print(f"Active Scans: {data.get('active_scans')}")
        print(f"Admin Status: {data.get('is_admin')}")
        print(f"\n❌ Threats Blocked: {'REMOVED' if 'threats_blocked' not in data else 'Still present'}")
        print(f"\nFull Response:\n{json.dumps(data, indent=2)}")
    else:
        print(f"Failed: {response.status_code}")
except Exception as e:
    print(f"Error: {e}")
