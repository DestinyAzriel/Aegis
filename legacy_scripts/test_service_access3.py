#!/usr/bin/env python3
"""
Test if we can access the service using requests
"""

import requests
import time

def test_service_access():
    try:
        # Wait a moment for the service to start
        time.sleep(2)
        
        # Try to access the health endpoint
        response = requests.get("http://127.0.0.1:8001/health", timeout=5)
        
        print(f"Response status code: {response.status_code}")
        print(f"Response content: {response.text}")
        
        return True
    except requests.exceptions.ConnectionError as e:
        print(f"Failed to connect to service: {e}")
        return False
    except Exception as e:
        print(f"Failed to access service: {e}")
        return False

if __name__ == "__main__":
    test_service_access()