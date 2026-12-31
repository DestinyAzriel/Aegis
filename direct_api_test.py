#!/usr/bin/env python3
"""
Direct API test to demonstrate actual data recovery on real files
"""

import requests
import json
from pathlib import Path
import time

def test_actual_recovery():
    """Test actual recovery on real files using direct API calls."""
    print("=== Aegis AI Data Recovery System - Direct API Test ===\n")
    
    # Load authentication token
    token_file = Path("~/.aegis_token").expanduser()
    if not token_file.exists():
        print("Error: Authentication token not found. Please install service first.")
        return
    
    with open(token_file, 'r') as f:
        token = f.read().strip()
    
    print(f"Loaded auth token: {token[:10]}...")
    
    # Test service connectivity
    try:
        print("Checking service health...")
        health_response = requests.get("http://127.0.0.1:8002/health", timeout=10)
        if health_response.status_code == 200:
            print("✓ Service is running and healthy")
        else:
            print(f"✗ Service health check failed: {health_response.status_code}")
            print(f"  Response: {health_response.text}")
            return
    except Exception as e:
        print(f"✗ Could not connect to service: {e}")
        return
    
    # Test device enumeration
    try:
        print("Enumerating storage devices...")
        devices_response = requests.get(
            "http://127.0.0.1:8002/devices",
            headers={"X-Aegis-Token": token},
            timeout=10
        )
        if devices_response.status_code == 200:
            devices = devices_response.json()
            print(f"✓ Found {len(devices)} storage devices")
            if devices:
                device = devices[0]
                print(f"  First device: {device.get('model', 'Unknown')} ({device.get('size_bytes', 0)} bytes)")
        else:
            print(f"⚠ Device enumeration failed: {devices_response.status_code}")
            print(f"  Response: {devices_response.text}")
    except Exception as e:
        print(f"⚠ Device enumeration error: {e}")
    
    # Test disk image listing
    try:
        print("Listing disk images...")
        images_response = requests.get(
            "http://127.0.0.1:8002/images",
            params={"path": "./images"},
            headers={"X-Aegis-Token": token},
            timeout=10
        )
        if images_response.status_code == 200:
            images = images_response.json()
            print(f"✓ Found {len(images)} disk images")
            if images:
                image = images[0]
                print(f"  Image: {image.get('name', 'Unknown')} ({image.get('size', 0)} bytes)")
        else:
            print(f"⚠ Image listing failed: {images_response.status_code}")
            print(f"  Response: {images_response.text}")
    except Exception as e:
        print(f"⚠ Image listing error: {e}")
    
    # Test actual scan on real disk image
    print("\n--- Starting Actual Recovery Scan ---")
    scan_data = {
        "source": "images/test_image_debug.img",
        "mode": "quick",
        "chunk_size": 4194304,
        "out_dir": "./direct_api_recovery",
        "ai_enabled": True,
        "policy": '{"quarantine": true}',
        "enterprise_features": False
    }
    
    print(f"Scan data: {json.dumps(scan_data, indent=2)}")
    
    try:
        print("Sending scan request...")
        scan_response = requests.post(
            "http://127.0.0.1:8002/start_scan",
            json=scan_data,
            headers={"X-Aegis-Token": token},
            timeout=30
        )
        
        print(f"Scan response status: {scan_response.status_code}")
        
        if scan_response.status_code == 200:
            scan_result = scan_response.json()
            print("✓ Scan request accepted successfully")
            print(f"  Job ID: {scan_result.get('job_id', 'N/A')}")
            print(f"  Session ID: {scan_result.get('session_id', 'N/A')}")
            
            # Monitor job progress
            job_id = scan_result.get('job_id')
            if job_id:
                print("\nMonitoring scan progress...")
                for i in range(30):  # Check progress 30 times
                    try:
                        job_response = requests.get(
                            f"http://127.0.0.1:8002/job/{job_id}",
                            headers={"X-Aegis-Token": token},
                            timeout=10
                        )
                        if job_response.status_code == 200:
                            job_status = job_response.json()
                            progress = job_status.get('progress', 0)
                            state = job_status.get('state', 'unknown')
                            print(f"  Progress: {progress:.1f}% (State: {state})")
                            
                            if state == 'completed':
                                print("✓ Scan completed successfully!")
                                break
                            elif state == 'failed':
                                print("✗ Scan failed!")
                                print(f"  Error: {job_status.get('error', 'Unknown error')}")
                                break
                        else:
                            print(f"  Failed to get job status: {job_response.status_code}")
                            print(f"  Response: {job_response.text}")
                    except Exception as e:
                        print(f"  Error monitoring job: {e}")
                    
                    time.sleep(2)  # Wait 2 seconds between checks
                
                # Try to recover artifacts
                session_id = scan_result.get('session_id')
                if session_id:
                    print("\n--- Starting Artifact Recovery ---")
                    try:
                        recover_response = requests.post(
                            f"http://127.0.0.1:8002/session/{session_id}/recover",
                            headers={"X-Aegis-Token": token},
                            timeout=30
                        )
                        
                        if recover_response.status_code == 200:
                            recover_result = recover_response.json()
                            print("✓ Artifact recovery completed successfully")
                            print(f"  Recovered {recover_result.get('recovered_count', 0)} artifacts")
                            print(f"  Output directory: {recover_result.get('output_dir', 'N/A')}")
                        else:
                            print(f"✗ Artifact recovery failed: {recover_response.status_code}")
                            print(f"  Response: {recover_response.text}")
                    except Exception as e:
                        print(f"✗ Artifact recovery error: {e}")
                
        else:
            print(f"✗ Scan request failed: {scan_response.status_code}")
            print(f"  Response: {scan_response.text}")
    except Exception as e:
        print(f"✗ Scan request error: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n=== Direct API Test Complete ===")

if __name__ == "__main__":
    test_actual_recovery()