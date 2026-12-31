"""
Test script to verify all backend features are working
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

print(f"Using auth token: {AUTH_TOKEN[:20]}..." if AUTH_TOKEN else "No auth token found")

def test_health():
    """Test health endpoint"""
    print("\n=== Testing Health Endpoint ===")
    response = requests.get(f"{BASE_URL}/health", headers=HEADERS)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.json()}")
    return response.status_code == 200

def test_devices():
    """Test device listing"""
    print("\n=== Testing Device Listing ===")
    response = requests.get(f"{BASE_URL}/devices", headers=HEADERS)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    else:
        print(f"Error: {response.text}")
    return response.status_code == 200

def test_device_read():
    """Test device hex read"""
    print("\n=== Testing Device Hex Read ===")
    response = requests.get(f"{BASE_URL}/device/PHYS:0/read?offset=0&length=512", headers=HEADERS)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Device: {data.get('device_id')}")
        print(f"Offset: {data.get('offset')}")
        print(f"Length: {data.get('length')}")
        print(f"Data (first 64 chars): {data.get('data_hex', '')[:64]}...")
    else:
        print(f"Error: {response.text}")
    return response.status_code == 200

def test_partition_map():
    """Test partition map"""
    print("\n=== Testing Partition Map ===")
    response = requests.get(f"{BASE_URL}/device/PHYS:0/partition_map", headers=HEADERS)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    else:
        print(f"Error: {response.text}")
    return response.status_code == 200

def test_start_scan():
    """Test scan initiation"""
    print("\n=== Testing Scan Initiation ===")
    scan_request = {
        "source": "C:\\Windows\\Temp",
        "mode": "quick",
        "chunk_size": 1048576,
        "out_dir": "./recovered",
        "ai_enabled": True,
        "policy": "default"
    }
    response = requests.post(f"{BASE_URL}/start_scan", json=scan_request, headers=HEADERS)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Job ID: {data.get('job_id')}")
        print(f"Session ID: {data.get('session_id')}")
        print(f"Status: {data.get('status')}")
        return True, data.get('job_id')
    else:
        print(f"Error: {response.text}")
        return False, None

def test_job_status(job_id):
    """Test job status retrieval"""
    print(f"\n=== Testing Job Status (ID: {job_id}) ===")
    response = requests.get(f"{BASE_URL}/job/{job_id}", headers=HEADERS)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    else:
        print(f"Error: {response.text}")
    return response.status_code == 200

def test_metrics():
    """Test metrics endpoint"""
    print("\n=== Testing Metrics Endpoint ===")
    response = requests.get(f"{BASE_URL}/metrics", headers=HEADERS)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        lines = response.text.split('\n')[:10]
        print("First 10 lines of metrics:")
        for line in lines:
            if line and not line.startswith('#'):
                print(f"  {line}")
    else:
        print(f"Error: {response.text}")
    return response.status_code == 200

def main():
    """Run all tests"""
    print("=" * 60)
    print("AEGIS AI BACKEND FEATURE VERIFICATION")
    print("=" * 60)
    
    results = {}
    
    # Test basic endpoints
    results['health'] = test_health()
    results['devices'] = test_devices()
    results['device_read'] = test_device_read()
    results['partition_map'] = test_partition_map()
    results['metrics'] = test_metrics()
    
    # Test scan workflow
    success, job_id = test_start_scan()
    results['start_scan'] = success
    
    if success and job_id:
        import time
        time.sleep(1)  # Wait a bit for job to start
        results['job_status'] = test_job_status(job_id)
    
    # Print summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{test_name:20s}: {status}")
    
    total = len(results)
    passed = sum(results.values())
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All backend features are working!")
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")

if __name__ == "__main__":
    try:
        main()
    except requests.exceptions.ConnectionError:
        print("\n❌ ERROR: Could not connect to backend server")
        print("Please ensure the server is running on http://localhost:8002")
        print("Start it with: python -m src.service.server")
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
