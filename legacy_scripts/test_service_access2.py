#!/usr/bin/env python3
"""
Test if we can access the service using socket
"""

import socket
import time

def test_service_access():
    try:
        # Wait a moment for the service to start
        time.sleep(2)
        
        # Try to connect to the service
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(5)
        
        # Try to connect to the service
        result = s.connect_ex(('127.0.0.1', 8001))
        
        if result == 0:
            print("Successfully connected to service")
            
            # Try to send a simple HTTP request
            request = "GET /health HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n"
            s.send(request.encode())
            
            # Receive the response
            response = s.recv(1024)
            print(f"Response: {response.decode()}")
            
            s.close()
            return True
        else:
            print(f"Failed to connect to service: {result}")
            s.close()
            return False
    except Exception as e:
        print(f"Failed to access service: {e}")
        return False

if __name__ == "__main__":
    test_service_access()