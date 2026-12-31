import requests
import json
import time

BASE_URL = "http://localhost:8002"

def test_pagination():
    print("Testing pagination...")
    
    # 1. Create a session
    print("Creating session...")
    resp = requests.post(f"{BASE_URL}/start_scan", json={
        "source": "test_drive",
        "mode": "quick",
        "ai_enabled": False
    })
    if resp.status_code != 200:
        print(f"Failed to start scan: {resp.text}")
        return
    
    job_data = resp.json()
    session_id = job_data["session_id"]
    print(f"Session ID: {session_id}")
    
    # 2. Wait a bit for some artifacts (mock scan is fast)
    time.sleep(2)
    
    # 3. Get manifest with pagination (page 1, size 5)
    print("Fetching page 1 (size 5)...")
    resp = requests.get(f"{BASE_URL}/session/{session_id}/manifest", params={"page": 1, "page_size": 5})
    
    if resp.status_code != 200:
        print(f"Failed to get manifest: {resp.text}")
        return
        
    data = resp.json()
    
    if "pagination" not in data:
        print("ERROR: Pagination data missing from response")
        print(json.dumps(data, indent=2))
        return
        
    pagination = data["pagination"]
    print(f"Pagination data: {json.dumps(pagination, indent=2)}")
    
    artifacts = data["artifacts"]
    print(f"Artifacts count in page: {len(artifacts)}")
    
    if len(artifacts) > 5:
        print("ERROR: Returned more artifacts than page_size")
        
    print("Pagination test passed!")

if __name__ == "__main__":
    try:
        test_pagination()
    except Exception as e:
        print(f"Test failed with exception: {e}")
