"""
API contract verification tests
"""

import json
import requests
import time


def test_health_endpoint():
    """Test the /health endpoint."""
    try:
        response = requests.get("http://127.0.0.1:8000/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "uptime" in data
        print("✓ /health endpoint test passed")
        return True
    except Exception as e:
        print(f"✗ /health endpoint test failed: {e}")
        return False


def test_devices_endpoint():
    """Test the /devices endpoint."""
    try:
        # This would require authentication in a real implementation
        response = requests.get("http://127.0.0.1:8000/devices")
        # For now, we expect a 401 due to missing auth
        assert response.status_code == 401
        print("✓ /devices endpoint authentication test passed")
        return True
    except Exception as e:
        print(f"✗ /devices endpoint test failed: {e}")
        return False


def test_cli_commands():
    """Test CLI command outputs match contracts."""
    import subprocess
    import tempfile
    import os
    
    try:
        # Test discover command with a temporary directory
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create a test image file
            test_img = os.path.join(temp_dir, "test.img")
            with open(test_img, 'wb') as f:
                f.write(b"test data" * 100)
            
            # Run discover command
            result = subprocess.run([
                "python", "aegisrecover.py", "discover", 
                "--folder", temp_dir
            ], capture_output=True, text=True)
            
            assert result.returncode == 0
            # Should output JSON
            data = json.loads(result.stdout)
            assert isinstance(data, list)
            assert len(data) == 1
            assert data[0]["name"] == "test.img"
            
        print("✓ CLI discover command test passed")
        return True
    except Exception as e:
        print(f"✗ CLI discover command test failed: {e}")
        return False


def run_contract_tests():
    """Run all API contract tests."""
    print("Running API contract verification tests...")
    
    tests = [
        test_health_endpoint,
        test_devices_endpoint,
        test_cli_commands
    ]
    
    passed = 0
    for test in tests:
        if test():
            passed += 1
    
    print(f"\n{passed}/{len(tests)} tests passed")
    return passed == len(tests)


if __name__ == "__main__":
    run_contract_tests()