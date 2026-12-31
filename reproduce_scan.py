import requests
import time
import json
import sys

BASE_URL = "http://localhost:8002"

def test_scan():
    print("1. Starting scan on images\\test_image_debug.img...")
    try:
        response = requests.post(f"{BASE_URL}/start_scan", json={
            "source": "images\\test_image_debug.img",
            "mode": "quick",
            "aiEnabled": True
        })
        response.raise_for_status()
        job = response.json()
        print(f"Scan started. Job ID: {job['job_id']}")
        
        job_id = job['job_id']
        
        while True:
            status_resp = requests.get(f"{BASE_URL}/job/{job_id}")
            status_resp.raise_for_status()
            status = status_resp.json()
            
            print(f"Status: {status['state']}, Progress: {status['progress']}%")
            
            if status['state'] in ['completed', 'failed', 'cancelled']:
                print(f"Final State: {status['state']}")
                if 'errors' in status and status['errors']:
                    print(f"Errors: {status['errors']}")
                break
            
            time.sleep(1)
            
    except Exception as e:
        print(f"Error: {e}")
        if hasattr(e, 'response') and e.response:
            print(f"Response: {e.response.text}")

if __name__ == "__main__":
    test_scan()
