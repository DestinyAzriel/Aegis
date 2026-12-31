#!/usr/bin/env python3
"""
Test if we can bind to port 8001
"""

import socket

def test_port_binding():
    try:
        # Create a socket
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        
        # Try to bind to port 8001
        s.bind(('0.0.0.0', 8001))
        
        # Listen for connections
        s.listen(1)
        
        print("Successfully bound to port 8001")
        
        # Close the socket
        s.close()
        
        return True
    except Exception as e:
        print(f"Failed to bind to port 8001: {e}")
        return False

if __name__ == "__main__":
    test_port_binding()