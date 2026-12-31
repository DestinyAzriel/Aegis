import requests
import json
import time
import os
import shutil

BASE_URL = "http://localhost:8002"
TEST_DIR = "./test_recovery_data"
OUTPUT_DIR = "./test_recovery_output"

def setup_test_data():
    if os.path.exists(TEST_DIR):
        shutil.rmtree(TEST_DIR)
    os.makedirs(TEST_DIR)
    
    # Create a test file
    # Create a test PNG file with valid header
    with open(os.path.join(TEST_DIR, "test_file.png"), "wb") as f:
        # PNG Magic Number: 89 50 4E 47 0D 0A 1A 0A
        f.write(b'\x89\x50\x4E\x47\x0D\x0A\x1A\x0A')
        f.write(b'\x00' * 1000) # Padding to exceed 512 bytes

def test_recovery():
    print("Testing recovery flow...")
    
    setup_test_data()
    
    # 1. Start Scan
    print("Starting scan...")
    resp = requests.post(f"{BASE_URL}/start_scan", json={
        "source": os.path.abspath(TEST_DIR),
        "mode": "quick",
        "ai_enabled": False
    })
    
    if resp.status_code != 200:
        print(f"Failed to start scan: {resp.text}")
        return
        
    session_id = resp.json()["session_id"]
    job_id = resp.json()["job_id"]
    print(f"Session ID: {session_id}")
    
    # 2. Wait for completion
    while True:
        status = requests.get(f"{BASE_URL}/job/{job_id}").json()
        if status["state"] == "completed":
            break
        time.sleep(1)
        
    # 3. Get Manifest
    print("Fetching manifest...")
    manifest = requests.get(f"{BASE_URL}/session/{session_id}/manifest").json()
    artifacts = manifest["artifacts"]
    
    if not artifacts:
        print("No artifacts found!")
        return
        
    artifact_id = artifacts[0]["artifact_id"]
    print(f"Found artifact: {artifact_id}")
    
    # 4. Test Content Download
    print("Testing content download...")
    content_resp = requests.get(f"{BASE_URL}/artifact/{session_id}/{artifact_id}/content")
    if content_resp.status_code == 200:
        print("Content download successful!")
        print(f"Content: {content_resp.text}")
    else:
        print(f"Content download failed: {content_resp.status_code}")
        
    # 5. Test Bulk Recovery
    print("Testing bulk recovery...")
    if os.path.exists(OUTPUT_DIR):
        shutil.rmtree(OUTPUT_DIR)
        
    recover_resp = requests.post(f"{BASE_URL}/session/{session_id}/recover", json={
        "artifact_ids": [artifact_id],
        "output_dir": os.path.abspath(OUTPUT_DIR)
    })
    
    if recover_resp.status_code == 200:
        result = recover_resp.json()
        print(f"Recovery result: {json.dumps(result, indent=2)}")
        
        # Verify file exists
        recovered_file = os.path.join(OUTPUT_DIR, "test_file.png")
        if os.path.exists(recovered_file):
            print("File successfully recovered to output directory!")
        else:
            print("File not found in output directory!")
    else:
        print(f"Recovery failed: {recover_resp.text}")

if __name__ == "__main__":
    try:
        test_recovery()
    except Exception as e:
        print(f"Test failed: {e}")
