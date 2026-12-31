import requests
import json

BASE_URL = "http://localhost:8002"

def test_device_enumeration():
    print("Testing device enumeration...")
    
    try:
        resp = requests.get(f"{BASE_URL}/devices")
        if resp.status_code == 200:
            devices = resp.json()
            print(f"Found {len(devices)} devices:")
            print(json.dumps(devices, indent=2))
            
            # Check if we have valid data
            if devices and len(devices) > 0:
                first_device = devices[0]
                if "model" in first_device and first_device["model"] != "Unknown":
                    print("SUCCESS: Device model detected correctly.")
                else:
                    print("WARNING: Device model might be missing.")
            else:
                print("WARNING: No devices found (this might be normal if running in a restricted VM).")
        else:
            print(f"Failed to list devices: {resp.status_code} - {resp.text}")
            
    except Exception as e:
        print(f"Test failed: {e}")

if __name__ == "__main__":
    test_device_enumeration()
