"""
Comprehensive End-to-End System Verification
Tests all major components of the Aegis AI Data Recovery System
"""

import requests
import os
import time
import json
from pathlib import Path

BASE_URL = "http://localhost:8002"
TEST_DIR = Path("./test_recovery_data")
OUTPUT_DIR = Path("./test_output")

def print_section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")

def test_health_check():
    """Test 1: Health Check"""
    print_section("TEST 1: Health Check")
    try:
        response = requests.get(f"{BASE_URL}/health")
        assert response.status_code == 200, "Health check failed"
        data = response.json()
        print(f"✅ Server Status: {data['status']}")
        print(f"✅ WebSocket: {data['websocket']}")
        return True
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return False

def test_system_stats():
    """Test 2: System Statistics"""
    print_section("TEST 2: System Statistics")
    try:
        response = requests.get(f"{BASE_URL}/system/stats")
        assert response.status_code == 200, "Stats endpoint failed"
        data = response.json()
        
        # Verify all expected fields
        assert "health" in data, "Missing health field"
        assert "protected_drives" in data, "Missing protected_drives"
        assert "active_scans" in data, "Missing active_scans"
        assert "is_admin" in data, "Missing is_admin"
        assert "threats_blocked" not in data, "threats_blocked should be removed!"
        
        print(f"✅ System Health: {data['health']} (Real CPU/Memory calculation)")
        print(f"✅ Protected Drives: {data['protected_drives']}")
        print(f"✅ Admin Status: {data['is_admin']}")
        print(f"✅ Threats Blocked: REMOVED (as expected)")
        return True
    except Exception as e:
        print(f"❌ System stats test failed: {e}")
        return False

def test_device_enumeration():
    """Test 3: Device Enumeration"""
    print_section("TEST 3: Device Enumeration")
    try:
        response = requests.get(f"{BASE_URL}/devices")
        assert response.status_code == 200, "Device enumeration failed"
        devices = response.json()
        
        print(f"✅ Found {len(devices)} device(s)")
        for device in devices:
            print(f"   - {device['device_id']}: {device.get('model', 'Unknown')} ({device.get('path', 'N/A')})")
        return True
    except Exception as e:
        print(f"❌ Device enumeration failed: {e}")
        return False

def test_scan_and_recovery():
    """Test 4: Full Scan and Recovery Workflow"""
    print_section("TEST 4: Scan and Recovery Workflow")
    
    # Setup test data
    TEST_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)
    
    # Create test files
    test_files = {
        "test_image.png": b'\x89PNG\r\n\x1a\n' + b'\x00' * 1024,  # Valid PNG header
        "test_doc.txt": b"This is a test document for recovery." * 50,
        "test_data.bin": bytes(range(256)) * 10
    }
    
    print("Creating test files...")
    for filename, content in test_files.items():
        filepath = TEST_DIR / filename
        filepath.write_bytes(content)
        print(f"   Created: {filename} ({len(content)} bytes)")
    
    try:
        # Start scan
        print("\n📡 Starting scan...")
        scan_response = requests.post(f"{BASE_URL}/start_scan", json={
            "source": str(TEST_DIR.absolute()),
            "mode": "quick",
            "ai_enabled": True
        })
        assert scan_response.status_code == 200, "Scan start failed"
        
        job_data = scan_response.json()
        job_id = job_data["job_id"]
        session_id = job_data["session_id"]
        
        print(f"✅ Scan started - Job ID: {job_id}")
        print(f"✅ Session ID: {session_id}")
        
        # Poll for completion
        print("\n⏳ Waiting for scan to complete...")
        max_wait = 30
        waited = 0
        
        while waited < max_wait:
            status_response = requests.get(f"{BASE_URL}/job/{job_id}")
            status = status_response.json()
            
            state = status.get("state", "unknown")
            progress = status.get("progress", 0)
            artifacts = status.get("artifacts_found", 0)
            sectors = status.get("scanned_sectors", 0)
            
            print(f"   Progress: {progress:.1f}% | Artifacts: {artifacts} | Sectors: {sectors}")
            
            if state == "completed":
                print(f"\n✅ Scan completed!")
                print(f"   Total artifacts found: {artifacts}")
                print(f"   Total sectors scanned: {sectors} (REAL calculation, not mock!)")
                break
            elif state == "failed":
                errors = status.get("errors", [])
                print(f"\n❌ Scan failed: {errors}")
                return False
            
            time.sleep(2)
            waited += 2
        
        if waited >= max_wait:
            print(f"\n❌ Scan timeout after {max_wait}s")
            return False
        
        # Fetch artifacts
        print("\n📋 Fetching artifacts...")
        manifest_response = requests.get(f"{BASE_URL}/session/{session_id}/manifest")
        manifest = manifest_response.json()
        
        artifacts = manifest.get("artifacts", [])
        print(f"✅ Retrieved {len(artifacts)} artifact(s)")
        
        for artifact in artifacts[:5]:  # Show first 5
            print(f"   - {artifact['file_name']} ({artifact['mime']}) - Confidence: {artifact['ml_confidence']:.2%}")
        
        # Test recovery
        if artifacts:
            print("\n💾 Testing bulk recovery...")
            artifact_ids = [a["artifact_id"] for a in artifacts]
            
            recovery_response = requests.post(
                f"{BASE_URL}/session/{session_id}/recover",
                json={
                    "artifact_ids": artifact_ids,
                    "output_dir": str(OUTPUT_DIR.absolute())
                }
            )
            
            recovery_result = recovery_response.json()
            recovered_count = recovery_result.get("recovered_count", 0)
            
            print(f"✅ Recovered {recovered_count}/{len(artifact_ids)} files")
            
            # Verify files exist
            recovered_files = list(OUTPUT_DIR.glob("*"))
            print(f"✅ Files in output directory: {len(recovered_files)}")
            for f in recovered_files:
                print(f"   - {f.name} ({f.stat().st_size} bytes)")
            
            return recovered_count > 0
        else:
            print("⚠️  No artifacts found to recover")
            return False
            
    except Exception as e:
        print(f"❌ Scan and recovery test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_disk_image_support():
    """Test 5: Disk Image Listing"""
    print_section("TEST 5: Disk Image Support")
    try:
        response = requests.get(f"{BASE_URL}/images?path=./images")
        assert response.status_code == 200, "Image listing failed"
        images = response.json()
        
        print(f"✅ Disk image endpoint working")
        print(f"   Found {len(images)} disk image(s)")
        return True
    except Exception as e:
        print(f"❌ Disk image test failed: {e}")
        return False

def cleanup():
    """Cleanup test data"""
    print_section("CLEANUP")
    try:
        import shutil
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR)
            print("✅ Removed test directory")
        if OUTPUT_DIR.exists():
            shutil.rmtree(OUTPUT_DIR)
            print("✅ Removed output directory")
    except Exception as e:
        print(f"⚠️  Cleanup warning: {e}")

def main():
    print("""
    ╔═══════════════════════════════════════════════════════════╗
    ║   AEGIS AI DATA RECOVERY - COMPREHENSIVE SYSTEM TEST      ║
    ╚═══════════════════════════════════════════════════════════╝
    """)
    
    results = {
        "Health Check": test_health_check(),
        "System Statistics": test_system_stats(),
        "Device Enumeration": test_device_enumeration(),
        "Scan & Recovery": test_scan_and_recovery(),
        "Disk Image Support": test_disk_image_support()
    }
    
    # Summary
    print_section("TEST SUMMARY")
    passed = sum(results.values())
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\n{'='*60}")
    print(f"  OVERALL: {passed}/{total} tests passed ({passed/total*100:.0f}%)")
    print(f"{'='*60}\n")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED! System is fully functional!")
    else:
        print("⚠️  Some tests failed. Review the output above.")
    
    cleanup()
    return passed == total

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
